#!/bin/bash
# CascadeBreaker full demo
# Runs Detective, Guardian, and What-If on two different patients.
set -e

# Use python3 if available, fall back to python
PYTHON=$(command -v python3 2>/dev/null || command -v python)

echo ""
echo "============================================================"
echo "  CASCADEBREAKER DEMO"
echo "============================================================"

echo ""
echo "─── PATIENT 1: Margaret Thompson, 79F ──────────────────────"
echo "    Scenario: Anticholinergic cascade → possible dementia misdiagnosis"
echo ""

echo "[1/5] Detective — full cascade analysis..."
$PYTHON main.py detective --patient margaret-001

echo ""
echo "[2/5] Guardian — checking oxybutynin pre-prescription..."
$PYTHON main.py guardian --patient margaret-001 --drug oxybutynin --indication "urge urinary incontinence"

echo ""
echo "[3/5] What-If — simulating oxybutynin deprescribing..."
$PYTHON main.py whatif --patient margaret-001 --drug oxybutynin

echo ""
echo "─── PATIENT 2: Robert Chen, 68M ────────────────────────────"
echo "    Scenario: NSAID-driven triple cascade (GI + BP + cough)"
echo ""

echo "[4/5] Detective — full cascade analysis..."
$PYTHON main.py detective --patient robert-chen

echo ""
echo "[5/5] AI Self-Review — verifying Margaret output meets goals..."
$PYTHON main.py review --log logs/latest_detective.json

echo ""
echo "============================================================"
echo "  Demo complete. Logs saved to logs/"
echo "============================================================"
echo ""
