#!/bin/bash
# Run all code quality checks

set -e

# Color output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}Running code quality checks${NC}"
echo ""

# Black (formatting)
echo -e "${YELLOW}Running Black (code formatting)...${NC}"
black --check src/ tests/
echo -e "${GREEN}✓ Black passed${NC}"
echo ""

# isort (import sorting)
echo -e "${YELLOW}Running isort (import sorting)...${NC}"
isort --check-only src/ tests/
echo -e "${GREEN}✓ isort passed${NC}"
echo ""

# flake8 (linting)
echo -e "${YELLOW}Running flake8 (linting)...${NC}"
flake8 src/ tests/ --max-line-length=100 --extend-ignore=E203,W503
echo -e "${GREEN}✓ flake8 passed${NC}"
echo ""

# mypy (type checking)
echo -e "${YELLOW}Running mypy (type checking)...${NC}"
mypy src/ --ignore-missing-imports
echo -e "${GREEN}✓ mypy passed${NC}"
echo ""

# pytest (tests)
echo -e "${YELLOW}Running pytest (tests)...${NC}"
pytest tests/ -v --cov=src --cov-report=term-missing
echo -e "${GREEN}✓ pytest passed${NC}"
echo ""

echo -e "${GREEN}All checks passed!${NC}"
