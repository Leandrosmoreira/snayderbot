#!/bin/bash
# Push all Docker images to registry

set -e

# Configuration
REGISTRY="${DOCKER_REGISTRY:-ghcr.io/your-org}"
PROJECT="polymarket-btc15m"
VERSION="${VERSION:-latest}"

# Color output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}Pushing Docker images to $REGISTRY${NC}"
echo "Version: $VERSION"
echo ""

# Login to registry (if needed)
if [ ! -z "$DOCKER_USERNAME" ] && [ ! -z "$DOCKER_PASSWORD" ]; then
    echo "$DOCKER_PASSWORD" | docker login $REGISTRY -u "$DOCKER_USERNAME" --password-stdin
fi

# Services to push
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

# Push each service
for service in "${SERVICES[@]}"; do
    echo -e "${YELLOW}Pushing $service:$VERSION...${NC}"
    docker push $REGISTRY/$PROJECT/$service:$VERSION

    if [ "$VERSION" != "latest" ]; then
        docker push $REGISTRY/$PROJECT/$service:latest
    fi

    echo -e "${GREEN}✓ $service pushed${NC}"
    echo ""
done

echo -e "${GREEN}All images pushed successfully!${NC}"
