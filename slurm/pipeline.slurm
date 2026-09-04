#!/bin/bash
#SBATCH --job-name=rnakg_pipeline
#SBATCH --output=results/slurm/pipeline_%j.out
#SBATCH --error=results/slurm/pipeline_%j.err
#SBATCH --time=08:00:00
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1

# Full data prep + featurization (heavy: RNA-FM + PubMedBERT over all nodes).
# Assumes raw data is already staged under data/raw/ (use --skip-download) or
# that the compute node has network access to fetch it.
#
#   sbatch slurm/pipeline.slurm

set -euo pipefail
module load anaconda3 2>/dev/null || true
source activate rnakg 2>/dev/null || true

mkdir -p results/slurm
CONFIG=configs/rna_interaction.yaml

# Everything except training (launch training separately, e.g. train_array.slurm).
python scripts/run_pipeline.py --config "$CONFIG" --skip-download --to featurize_graph
python scripts/report_links.py --config "$CONFIG"

echo "pipeline done"
