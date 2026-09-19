#!/bin/bash
#SBATCH --job-name=rnakg_pipeline
#SBATCH --output=results/slurm/pipeline_%j.out
#SBATCH --error=results/slurm/pipeline_%j.err
#SBATCH --time=08:00:00
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
# Edit partition/account for your cluster, e.g.:
#SBATCH --partition=gpu
# #SBATCH --account=YOUR_ACCOUNT

# RNA-RNA data prep + featurization (RNA-FM node embeddings + relation text encoder).
# Disease stages are skipped automatically when graph.include_disease is false.
#
# Prerequisites:
#   - Repo checked out; this script cds to the submit directory
#   - Conda/venv with requirements.txt installed (edit CONDA_ENV below)
#   - Raw NPInter + Rfam under data/raw/ OR network access for download
#   - Prefer downloading on a login node first:
#       python scripts/download_data.py
#       python scripts/download_data.py --only mirbase
#
#   sbatch slurm/pipeline.slurm

set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$(pwd)}"

# --- edit for your cluster ---
CONDA_ENV="${CONDA_ENV:-rnakg}"
module load anaconda3 2>/dev/null || module load conda 2>/dev/null || true
# shellcheck disable=SC1091
source activate "$CONDA_ENV" 2>/dev/null || conda activate "$CONDA_ENV" 2>/dev/null || true
# ---------------------------

mkdir -p results/slurm
CONFIG=configs/rna_interaction.yaml

# Everything except training (launch training separately via train_array.slurm).
# Drop --skip-download if raw data is not yet staged and the node has network.
python scripts/run_pipeline.py --config "$CONFIG" --skip-download --to featurize_graph
python scripts/report_links.py --config "$CONFIG"

echo "pipeline done — integrated bundle at data/embeddings/rna_interactions/integrated/"
echo "check feature_coverage.json for rna_fm_used=true before training"
