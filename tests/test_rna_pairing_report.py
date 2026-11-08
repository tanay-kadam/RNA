from pathlib import Path

import numpy as np
import pytest

from scripts.report_rna_pairing import evidence_masks, validation_threshold


def test_threshold_selection_uses_validation_scores_and_rejects_one_class() -> None:
    assert validation_threshold(np.array([0,0,1,1]),np.array([.1,.2,.8,.9])) == pytest.approx(.8)
    with pytest.raises(ValueError,match='both validation classes'):
        validation_threshold(np.zeros(4),np.arange(4))


def test_evidence_join_uses_stable_ids_handles_reversed_pairs_and_excludes_proteins(tmp_path: Path) -> None:
    nodes=tmp_path/'nodes.tsv';edges=tmp_path/'edges.tsv'
    nodes.write_text('node_id\nRNA2\nRNA0\nRNA1\nPROTEIN\n')
    edges.write_text('node_a\tnode_b\tedge_kind\trelation_id\n'
                     'RNA0\tRNA1\trna_rna\tbinding__experimental_direct\n'
                     'RNA1\tRNA0\trna_rna\tbinding__literature_curated\n'
                     'RNA2\tRNA0\trna_rna\tmirna_target__clip_anchored_prediction\n'
                     'RNA2\tRNA1\trna_protein\tbinding__experimental_direct\n')
    masks=evidence_masks(nodes,edges,np.array([1,2,0]),np.array([[1,0],[0,2],[2,1]]))
    np.testing.assert_array_equal(masks['source_experimental_direct'],[True,False,False])
    np.testing.assert_array_equal(masks['source_literature_curated'],[True,False,False])
