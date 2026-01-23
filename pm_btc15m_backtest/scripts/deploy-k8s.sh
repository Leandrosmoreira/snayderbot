#!/bin/bash
# Deploy to Kubernetes using Kustomize

set -e

# Configuration
ENVIRONMENT="${1:-dev}"
NAMESPACE="btc15m-backtest"

# Color output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

if [[ ! "$ENVIRONMENT" =~ ^(dev|staging|production)$ ]]; then
    echo -e "${RED}Error: Invalid environment '$ENVIRONMENT'${NC}"
    echo "Usage: $0 <dev|staging|production>"
    exit 1
fi

echo -e "${GREEN}Deploying to $ENVIRONMENT environment${NC}"
echo "Namespace: $NAMESPACE"
echo ""

# Check if kubectl is available
if ! command -v kubectl &> /dev/null; then
    echo -e "${RED}Error: kubectl not found${NC}"
    exit 1
fi

# Check cluster connection
echo -e "${YELLOW}Checking cluster connection...${NC}"
if ! kubectl cluster-info &> /dev/null; then
    echo -e "${RED}Error: Cannot connect to Kubernetes cluster${NC}"
    exit 1
fi

# Apply configuration
echo -e "${YELLOW}Applying Kustomize configuration...${NC}"
kubectl apply -k k8s/overlays/$ENVIRONMENT

echo ""
echo -e "${YELLOW}Waiting for deployments to be ready...${NC}"

# Wait for deployments
DEPLOYMENTS=(
    "discovery"
    "book-capture"
    "prints-capture"
)

for deployment in "${DEPLOYMENTS[@]}"; do
    echo -e "${YELLOW}Waiting for $deployment...${NC}"
    kubectl rollout status deployment/$deployment -n $NAMESPACE --timeout=5m
    echo -e "${GREEN}✓ $deployment ready${NC}"
done

echo ""
echo -e "${GREEN}Deployment complete!${NC}"
echo ""
echo "To view status:"
echo "  kubectl get pods -n $NAMESPACE"
echo ""
echo "To view logs:"
echo "  kubectl logs -f deployment/discovery -n $NAMESPACE"
