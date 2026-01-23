#!/bin/bash
# Build all Docker images for the BTC 15m backtest pipeline

set -e

# Configuration
REGISTRY="${DOCKER_REGISTRY:-ghcr.io/your-org}"
PROJECT="polymarket-btc15m"
VERSION="${VERSION:-latest}"

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}Building Docker images for $PROJECT${NC}"
echo "Registry: $REGISTRY"
echo "Version: $VERSION"
echo ""

# Services to build
SERVICES=(
    "discovery"
    "book-capture"
    "prints-capture"
    "wallet-tracker"
    "joiner"
    "replay"
    "kpi"
    "orchestrator"
)

# Build each service
for service in "${SERVICES[@]}"; do
    echo -e "${YELLOW}Building $service...${NC}"

    docker build \
        -f docker/Dockerfile.$service \
        -t $REGISTRY/$PROJECT/$service:$VERSION \
        -t $REGISTRY/$PROJECT/$service:latest \
        .

    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ $service built successfully${NC}"
    else
        echo -e "${RED}✗ Failed to build $service${NC}"
        exit 1
    fi
    echo ""
done

echo -e "${GREEN}All images built successfully!${NC}"
echo ""
echo "To push images, run:"
echo "  ./scripts/push-images.sh"
