#!/bin/bash
# Run a complete backtest for a specific date

set -e

# Configuration
DATE="${1:-$(date -d 'yesterday' +%Y-%m-%d)}"
SCENARIOS="${2:-S0_baseline,S1_pre_active,S2_observe_next3,S3_warm_start}"
OUTPUT_DIR="${3:-./data/reports}"

# Color output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}Running backtest pipeline for $DATE${NC}"
echo "Scenarios: $SCENARIOS"
echo "Output: $OUTPUT_DIR"
echo ""

# Step 1: Join streams
echo -e "${YELLOW}Step 1/3: Joining streams...${NC}"
python -m src.joiner.main_join --date "$DATE"

if [ $? -ne 0 ]; then
    echo -e "${RED}Error: Stream joining failed${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Streams joined${NC}"
echo ""

# Step 2: Validate data quality
echo -e "${YELLOW}Step 2/3: Validating data quality...${NC}"
QUALITY_SCORE=$(cat "data/processed/$DATE/data_quality.json" | jq -r '.quality_score')

echo "Quality score: $QUALITY_SCORE"

if (( $(echo "$QUALITY_SCORE < 0.90" | bc -l) )); then
    echo -e "${YELLOW}Warning: Low data quality score ($QUALITY_SCORE < 0.90)${NC}"
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
else
    echo -e "${GREEN}✓ Data quality OK${NC}"
fi
echo ""

# Step 3: Run replay
echo -e "${YELLOW}Step 3/3: Running replay...${NC}"
python -m src.replay.main_replay \
    --date "$DATE" \
    --scenarios "$SCENARIOS" \
    --output "$OUTPUT_DIR"

if [ $? -ne 0 ]; then
    echo -e "${RED}Error: Replay failed${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Replay complete${NC}"
echo ""

# Step 4: Calculate KPIs
echo -e "${YELLOW}Step 4/4: Calculating KPIs...${NC}"
python -m src.kpi.main_kpi \
    --date "$DATE" \
    --input "$OUTPUT_DIR/$DATE" \
    --output "$OUTPUT_DIR/$DATE"

if [ $? -ne 0 ]; then
    echo -e "${RED}Error: KPI calculation failed${NC}"
    exit 1
fi
echo -e "${GREEN}✓ KPIs calculated${NC}"
echo ""

# Display report location
echo -e "${GREEN}Backtest complete!${NC}"
echo ""
echo "Reports generated:"
echo "  JSON: $OUTPUT_DIR/$DATE/report.json"
echo "  HTML: $OUTPUT_DIR/$DATE/report.html"
echo ""
echo "To view HTML report:"
echo "  open $OUTPUT_DIR/$DATE/report.html"
