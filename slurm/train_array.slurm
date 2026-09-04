#!/bin/bash
#SBATCH --job-name=rnakg_train
#SBATCH --output=results/slurm/train_%A_%a.out
#SBATCH --error=results/slurm/train_%A_%a.err
#SBATCH --time=04:00:00
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --gres=gpu:1
#SBATCH --array=0-11

# Baseline + ablation sweep over (model x split x ablation) as a SLURM array.
# Requires the integrated bundle from slurm/pipeline.slurm to exist.
#
#   sbatch slurm/train_array.slurm
#
# Edit TARGET below (rna_rna or rna_disease). For rna_disease, build the graph
# with graph.include_disease: true first.

set -euo pipefail
module load anaconda3 2>/dev/null || true
source activate rnakg 2>/dev/null || true
mkdir -p results/slurm

CONFIG=configs/rna_interaction.yaml
TARGET=rna_rna

# One entry per array index: "model split ablation".
CONFIGS=(
  "rgcn random none"
  "sage random none"
  "hgt  random none"
  "rgcn random noRNAFM"
  "rgcn random noGraph"
  "rgcn cold_rna none"
  "sage cold_rna none"
  "hgt  cold_rna none"
  "rgcn cold_disease none"
  "rgcn cold_both none"
  "hgt  cold_disease none"
  "sage cold_both none"
)

read -r MODEL SPLIT ABL <<< "${CONFIGS[$SLURM_ARRAY_TASK_ID]}"
RUN_NAME="kg_${TARGET}_${MODEL}_${SPLIT}_${ABL}"

echo "running $RUN_NAME"
python scripts/train_kg.py \
  --config "$CONFIG" \
  --target "$TARGET" \
  --model "$MODEL" \
  --split "$SPLIT" \
  --ablation "$ABL" \
  --run-name "$RUN_NAME"
