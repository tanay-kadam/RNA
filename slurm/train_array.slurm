#!/bin/bash
#SBATCH --job-name=rnakg_train
#SBATCH --output=results/slurm/train_%A_%a.out
#SBATCH --error=results/slurm/train_%A_%a.err
#SBATCH --time=04:00:00
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:1
#SBATCH --array=0-7
# Edit partition/account for your cluster, e.g.:
#SBATCH --partition=gpu
# #SBATCH --account=YOUR_ACCOUNT

# RNA-RNA link-prediction sweep: (model x split x ablation).
# Requires the integrated bundle from slurm/pipeline.slurm:
#   data/embeddings/rna_interactions/integrated/rna_features.npy
#
#   sbatch slurm/train_array.slurm
#
# Disease cold-start / rna_disease jobs are intentionally omitted here.
# After enabling graph.include_disease and rebuilding, add those cells manually.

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
TARGET=rna_rna

# One entry per array index: "model split ablation"
CONFIGS=(
  "rgcn random none"
  "sage random none"
  "hgt  random none"
  "rgcn random noRNAFM"
  "rgcn random noGraph"
  "rgcn cold_rna none"
  "sage cold_rna none"
  "hgt  cold_rna none"
)

read -r MODEL SPLIT ABL <<< "${CONFIGS[$SLURM_ARRAY_TASK_ID]}"
RUN_NAME="kg_${TARGET}_${MODEL}_${SPLIT}_${ABL}"

echo "running $RUN_NAME on $(hostname)"
python scripts/train_kg.py \
  --config "$CONFIG" \
  --target "$TARGET" \
  --model "$MODEL" \
  --split "$SPLIT" \
  --ablation "$ABL" \
  --run-name "$RUN_NAME"
