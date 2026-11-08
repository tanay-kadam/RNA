"""Native sampled-training adapters for the fixed RNA/PPI protocols."""
from __future__ import annotations

import ast
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F


def native_persistence(root: Path, spec: dict) -> object:
    """Preserve native persistence/image formulas and define the empty-diagram limit."""
    import networkx as nx
    import gudhi as gd
    source = root / "third_party/leaderboard/liulizhi1996__TopoLink/src/utils/tda_utils.py"
    tree = ast.parse(source.read_text())
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in {"persistence_diagram", "persistence_images"}]
    context = dict(np=np, nx=nx, gd=gd)
    exec(compile(tree, str(source), "exec"), context)

    @lru_cache(maxsize=spec["pi_cache_size"])
    def image(index: int) -> np.ndarray:
        ns, ne = cache["node_offsets"][index:index+2]
        es, ee = cache["edge_offsets"][index:index+2]
        adjacency = np.zeros((int(ne-ns), int(ne-ns)))
        row, col = cache["edge_index"][:, es:ee]
        adjacency[row, col] = 1
        diagram = context["persistence_diagram"](adjacency, "degree")
        if not diagram.size:
            return np.zeros((spec["pi_dimension"], spec["pi_dimension"]), dtype=np.float32)
        return context["persistence_images"](diagram, resolution=(spec["pi_dimension"],)*2).astype(np.float32)

    cache = None
    def apply(current: dict, index: int) -> np.ndarray:
        nonlocal cache
        if cache is not current:
            image.cache_clear()
            cache = current
        return image(index)
    return apply


def native_classes(path: Path, names: set[str]) -> SimpleNamespace:
    """Load released classes without executing dataset downloads or CLI imports."""
    from torch_geometric.nn import GCNConv, SAGEConv, JumpingKnowledge
    tree = ast.parse(path.read_text())
    tree.body = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name in names]
    assert {node.name for node in tree.body} == names
    context = dict(torch=torch, nn=nn, F=F, np=np, GCNConv=GCNConv, SAGEConv=SAGEConv, JumpingKnowledge=JumpingKnowledge)
    exec(compile(tree, str(path), "exec"), context)
    return SimpleNamespace(**{name: context[name] for name in names})


class AuthorSampled(nn.Module):
    """Use native encoders with actual neighborhood, partition, or walk sampling."""
    def __init__(self, root: Path, spec: dict, n: int, width: int, hidden: int,
                 edges: torch.Tensor) -> None:
        super().__init__()
        from torch_geometric.data import Data
        from torch_geometric.loader import ClusterData, GraphSAINTRandomWalkSampler, NeighborSampler
        self.spec, self.n = spec, n
        self.edges = edges.cpu()
        source = root / "third_party/leaderboard" / spec["source"]
        self.mode = spec["sampling"]
        if self.mode == "neighbor":
            native = native_classes(source, {"SAGE", "LinkPredictor"})
            self.encoder = native.SAGE(width, hidden, hidden, len(spec["fanouts"]), spec["dropout"])
            self.sampler = NeighborSampler(self.edges, sizes=spec["fanouts"], num_nodes=n,
                                           batch_size=spec["seed_batch_size"], num_workers=0)
        else:
            native = native_classes(source, {"GCN", "LinkPredictor"})
            self.encoder = native.GCN(width, hidden, hidden, spec["layers"], spec["dropout"])
            graph = Data(edge_index=self.edges, num_nodes=n, n_id=torch.arange(n))
            if self.mode == "cluster":
                self.clusters = ClusterData(graph, num_parts=min(spec["partitions"], n), recursive=False,
                                             log=False)
            else:
                from torch_geometric.utils import subgraph
                warm = torch.unique(self.edges)
                compact, _ = subgraph(warm, self.edges, relabel_nodes=True, num_nodes=n)
                graph = Data(edge_index=compact, num_nodes=len(warm), n_id=warm)
                self.sampler = GraphSAINTRandomWalkSampler(graph, batch_size=spec["walk_starts"],
                    walk_length=spec["walk_length"], num_steps=1, sample_coverage=0, log=False)
        self.predictor = native.LinkPredictor(hidden, hidden, 1, spec["decoder_layers"], spec["dropout"])
        self.sampled_steps = 0

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, *args: object) -> torch.Tensor:
        """Inference uses all available training edges, as in the released baselines."""
        if self.mode != "neighbor":
            return self.encoder(x, edge_index)
        for i, conv in enumerate(self.encoder.convs):
            x = conv(x, edge_index)
            if i != len(self.encoder.convs) - 1:
                x = F.relu(x)
                x = F.dropout(x, self.spec["dropout"], training=self.training)
        return x

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        """Retain the released symmetric Hadamard prediction head."""
        return torch.logit(self.predictor(z[pairs[:, 0]], z[pairs[:, 1]]).reshape(-1).clamp(1e-7, 1-1e-7))

    def training_loss(self, x: torch.Tensor, edges: torch.Tensor, pairs: torch.Tensor,
                      labels: torch.Tensor) -> torch.Tensor:
        """Sample structure while retaining the common, fixed supervised pairs."""
        self.sampled_steps += 1
        seeds = torch.unique(pairs.cpu())
        if self.mode == "neighbor":
            _, nodes, adjs = self.sampler.sample(seeds)
            z = self.encoder(x[nodes.to(x.device)], [adj.to(x.device) for adj in adjs])
            mapping = torch.full((self.n,), -1, dtype=torch.long, device=x.device)
            mapping[nodes[:len(seeds)].to(x.device)] = torch.arange(len(seeds), device=x.device)
            local = mapping[pairs]
        else:
            from torch_geometric.utils import subgraph
            if self.mode == "cluster":
                permutation = self.clusters.partition.node_perm
                membership = torch.empty(self.n, dtype=torch.long)
                ptr = self.clusters.partition.partptr
                for i in range(len(ptr)-1):
                    membership[permutation[ptr[i]:ptr[i+1]]] = i
                selected = torch.unique(membership[seeds])
                nodes = torch.cat([permutation[ptr[i]:ptr[i+1]] for i in selected])
            else:
                sampled = next(iter(self.sampler))
                nodes = torch.unique(torch.cat([sampled.n_id, seeds]))
            local_edges, _ = subgraph(nodes, self.edges, relabel_nodes=True, num_nodes=self.n)
            mapping = torch.full((self.n,), -1, dtype=torch.long, device=x.device)
            mapping[nodes.to(x.device)] = torch.arange(len(nodes), device=x.device)
            local = mapping[pairs]
            z = self.encoder(x[nodes.to(x.device)], local_edges.to(x.device))
        assert (local >= 0).all()
        return F.binary_cross_entropy_with_logits(self.score(z, local, 0), labels)


class AuthorSampledAGDN(nn.Module):
    """Run the released AGDN with native DGL GraphSAINT walk sampling."""
    def __init__(self, root: Path, spec: dict, n: int, width: int, hidden: int,
                 edges: torch.Tensor) -> None:
        super().__init__()
        import dgl
        from src.models.author_linkpred import load_module
        if spec.get("native_factory_file"):
            import hashlib
            path = root / spec["native_factory_file"]
            factory = load_module("sampled_native_factory_" + hashlib.sha256(str(path).encode()).hexdigest()[:16], path)
            module = factory.author_module(root, spec["source"])
        else:
            from src.models.leaderboard_variants import author_module
            module = author_module(root, spec["source"])
        dgl.seed(spec.get("experiment_seed", 0))
        dgl.random.seed(spec.get("experiment_seed", 0))
        self.n, self.spec = n, spec
        self.graph = dgl.graph((edges[0].cpu(), edges[1].cpu()), num_nodes=n)
        warm = torch.unique(edges.cpu())
        self.sampling_graph = dgl.node_subgraph(self.graph, warm)
        self.sampling_graph.ndata["project_id"] = warm
        self.sampler = dgl.dataloading.SAINTSampler("walk", (spec["walk_starts"], spec["walk_length"]))
        self.encoder = module.AGDN(width, hidden, hidden, spec["layers"], spec["heads"], spec["diffusion_hops"],
                                  dropout=.2, input_drop=.1, attn_drop=.1)
        self.predictor = module.LinkPredictor(hidden * spec["heads"], hidden, 1, 3, .2)

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, *args: object) -> torch.Tensor:
        import dgl
        graph = dgl.add_self_loop(dgl.graph((edge_index[0], edge_index[1]), num_nodes=self.n, device=x.device))
        return self.encoder(graph, x)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        return self.predictor(z[pairs[:, 0]], z[pairs[:, 1]]).reshape(-1)

    def training_loss(self, x: torch.Tensor, edges: torch.Tensor, pairs: torch.Tensor,
                      labels: torch.Tensor) -> torch.Tensor:
        import dgl
        sampled = self.sampler.sample(self.sampling_graph, torch.tensor([0]))
        nodes = torch.unique(torch.cat([sampled.ndata["project_id"], pairs.detach().cpu().reshape(-1)]))
        graph = dgl.add_self_loop(dgl.node_subgraph(self.graph, nodes)).to(x.device)
        mapping = torch.full((self.n,), -1, dtype=torch.long, device=x.device)
        ids = graph.ndata[dgl.NID]
        mapping[ids] = torch.arange(len(ids), device=x.device)
        z = self.encoder(graph, x[ids])
        return F.binary_cross_entropy_with_logits(self.score(z, mapping[pairs], 0), labels)


class AuthorAnchorSAGE(nn.Module):
    """Preserve the released SAGE ensemble and learned anchor-distance decoder."""
    def __init__(self, root: Path, spec: dict, n: int, hidden: int, edges: torch.Tensor) -> None:
        super().__init__()
        from scipy.sparse import csr_matrix
        from scipy.sparse.csgraph import shortest_path
        from src.models.author_linkpred import load_module
        base = root / "third_party/leaderboard/lbn187__DLGNN"
        native = load_module("remaining_anchor_sage", base / "graphsage.py")
        predictor = native_classes(base / "link_pred.py", {"LinkPredictor"})
        self.embedding = nn.Embedding(n, hidden)
        self.encoder = native.GraphSAGE(hidden, hidden, hidden, [2], False, .3, "cpu")
        self.predictor = predictor.LinkPredictor(hidden, hidden, 1, 3, .3, [1], "cpu")
        array = edges.cpu().numpy()
        warm = np.unique(array)
        rng = np.random.default_rng(spec["preprocessing_seed"])
        anchors = rng.choice(warm, spec["anchors"], replace=True)
        graph = csr_matrix((np.ones(array.shape[1]), (array[0], array[1])), shape=(n, n))
        distances = shortest_path(graph, directed=False, unweighted=True, indices=anchors)
        # The native BFS caps unreachable distances only; finite paths are not clipped.
        distances[~np.isfinite(distances)] = spec["unreachable_distance"]
        means = distances.mean(axis=0)
        pairs = spec["training_pairs"]
        scale = (means[pairs[:, 0]] + means[pairs[:, 1]]).max()
        self.register_buffer("anchor_ids", torch.as_tensor(anchors))
        self.register_buffer("mean_distances", torch.as_tensor(means, dtype=torch.float32))
        self.register_buffer("distance_scale", torch.as_tensor(max(float(scale), 1e-12)))
        self.weight = spec["distance_weight"]

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, *args: object) -> torch.Tensor:
        from torch_sparse import SparseTensor
        adjacency = SparseTensor.from_edge_index(edge_index, sparse_sizes=(len(x), len(x))).coalesce()
        return self.encoder(self.embedding.weight, adjacency)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        distance = (self.mean_distances[pairs[:, 0]] + self.mean_distances[pairs[:, 1]]) / self.distance_scale * self.weight
        values = self.predictor(z[pairs[:, 0]], z[pairs[:, 1]], distance[:, None])
        return torch.logit(values.reshape(-1).clamp(1e-7, 1-1e-7))


class TreatmentLookup:
    """Represent native k-core co-membership without a quadratic dense allocation."""
    def __init__(self, groups: np.ndarray) -> None:
        self.groups = groups

    def __getitem__(self, key: tuple) -> object:
        a, b = key
        return self.groups[a] == self.groups[b]


class AuthorCFLP(nn.Module):
    """Native JKNet, treatment-conditioned decoder and counterfactual objective."""
    def __init__(self, root: Path, spec: dict, n: int, width: int, hidden: int,
                 edges: torch.Tensor, x: torch.Tensor) -> None:
        super().__init__()
        import networkx as nx
        import scipy.sparse as sp
        from scipy.spatial.distance import cdist
        base = root / "third_party/leaderboard/DM2-ND__CFLP"
        native = native_classes(base / "models.py", {"CFLP", "GNN", "Decoder"})
        self.model = native.CFLP(width, hidden, hidden, .3, gnn_type="GCN", jk_mode="mean", dec="hadamard")
        self.n, self.spec = n, spec
        array = edges.cpu().numpy()
        graph = nx.Graph()
        graph.add_nodes_from(range(n))
        graph.add_edges_from(array.T.tolist())
        core = nx.core_number(graph)
        groups = np.asarray([core[i] for i in range(n)]) - 1
        self.register_buffer("core_groups", torch.as_tensor(groups))
        pairs = np.unique(np.sort(spec["training_pairs"], axis=1), axis=0)
        warm = np.unique(pairs)
        self.register_buffer("training_nodes", torch.as_tensor(warm))
        mapping = np.full(n, -1, dtype=np.int64)
        mapping[warm] = np.arange(len(warm))
        compact_pairs = mapping[pairs]
        keep = (mapping[array] >= 0).all(axis=0)
        compact_edges = mapping[array[:, keep]]
        adjacency = sp.csr_matrix((np.ones(keep.sum()), (compact_edges[0], compact_edges[1])), shape=(len(warm), len(warm)))
        distances = cdist(x.detach().cpu().numpy()[warm], x.detach().cpu().numpy()[warm], "euclidean")
        threshold = np.percentile(distances, spec["cf_distance_percentile"])
        np.fill_diagonal(distances, distances.max()+1)
        neighbors = np.argsort(distances, axis=1)
        tree = ast.parse((base / "cf_utils.py").read_text())
        tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in {"get_CF_single", "calc_disc"}]
        class NumpySparseOutputs:
            def __getattr__(self, name: str) -> object:
                return getattr(np, name)

            def zeros(self, shape: tuple) -> sp.dok_matrix:
                return sp.dok_matrix(shape, dtype=np.float64)
        context = dict(np=NumpySparseOutputs(), torch=torch, F=F)
        exec(compile(tree, str(base / "cf_utils.py"), "exec"), context)
        treatment, labels, donor0, donor1 = context["get_CF_single"]((adjacency, distances, neighbors,
            TreatmentLookup(groups[warm]), threshold, compact_pairs, False))
        aa, bb = compact_pairs.T
        treatment = np.asarray(treatment.tocsr()[aa, bb]).reshape(-1)
        labels = np.asarray(labels.tocsr()[aa, bb]).reshape(-1)
        donors = [warm[value.reshape(-1, 2)] for value in [donor0, donor1] if value.size]
        self.register_buffer("cf_codes", torch.as_tensor(pairs @ np.array([n, 1])))
        self.register_buffer("cf_treatment", torch.as_tensor(treatment, dtype=torch.float32))
        self.register_buffer("cf_labels", torch.as_tensor(labels, dtype=torch.float32))
        self.register_buffer("cf_donors", torch.as_tensor(np.concatenate(donors) if donors else np.empty((0, 2), dtype=np.int64)))
        self.discrepancy = context["calc_disc"]

    def encode(self, x: torch.Tensor, edge_index: torch.Tensor, *args: object) -> torch.Tensor:
        return self.model.encoder(edge_index, x)

    def treatment(self, pairs: torch.Tensor) -> torch.Tensor:
        return (self.core_groups[pairs[:, 0]] == self.core_groups[pairs[:, 1]]).float()

    def score(self, z: torch.Tensor, pairs: torch.Tensor, relation: int) -> torch.Tensor:
        return self.model.decoder(z[pairs[:, 0]], z[pairs[:, 1]], self.treatment(pairs)).reshape(-1)

    def training_loss(self, x: torch.Tensor, edges: torch.Tensor, pairs: torch.Tensor,
                      labels: torch.Tensor) -> torch.Tensor:
        pairs = pairs.sort(dim=1).values
        codes = pairs[:, 0]*self.n + pairs[:, 1]
        indexes = torch.searchsorted(self.cf_codes, codes)
        assert torch.equal(self.cf_codes[indexes], codes)
        from torch_geometric.utils import subgraph
        nodes = self.training_nodes
        mapping = torch.full((self.n,), -1, dtype=torch.long, device=x.device)
        mapping[nodes] = torch.arange(len(nodes), device=x.device)
        compact_edges, _ = subgraph(nodes, edges, relabel_nodes=True, num_nodes=self.n)
        z, factual, counterfactual = self.model(compact_edges, x[nodes], mapping[pairs], self.treatment(pairs), self.cf_treatment[indexes])
        cf_labels = self.cf_labels[indexes]
        weight = (len(cf_labels)-cf_labels.sum()) / cf_labels.sum().clamp_min(1)
        loss = F.binary_cross_entropy_with_logits(factual.reshape(-1), labels)
        loss = loss + self.spec["alpha"] * F.binary_cross_entropy_with_logits(counterfactual.reshape(-1), cf_labels, pos_weight=weight)
        if len(self.cf_donors):
            selected = torch.randperm(len(self.cf_donors), device=x.device)[:min(len(pairs), self.spec["discrepancy_pairs"])]
            loss = loss + self.spec["beta"] * self.discrepancy("lin", z, mapping[pairs], mapping[self.cf_donors[selected]])
        return loss
