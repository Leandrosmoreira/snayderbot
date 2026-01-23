#!/bin/bash
# Setup local development environment

set -e

# Color output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}Setting up development environment${NC}"
echo ""

# Check Python version
echo -e "${YELLOW}Checking Python version...${NC}"
PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
REQUIRED_VERSION="3.11"

if [ "$(printf '%s\n' "$REQUIRED_VERSION" "$PYTHON_VERSION" | sort -V | head -n1)" != "$REQUIRED_VERSION" ]; then
    echo -e "${RED}Error: Python $REQUIRED_VERSION or higher required (found $PYTHON_VERSION)${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Python $PYTHON_VERSION${NC}"
echo ""

# Create virtual environment
echo -e "${YELLOW}Creating virtual environment...${NC}"
python3 -m venv venv
source venv/bin/activate
echo -e "${GREEN}✓ Virtual environment created${NC}"
echo ""

# Upgrade pip
echo -e "${YELLOW}Upgrading pip...${NC}"
pip install --upgrade pip
echo ""

# Install dependencies
echo -e "${YELLOW}Installing dependencies...${NC}"
pip install -r requirements.txt
echo -e "${GREEN}✓ Dependencies installed${NC}"
echo ""

# Install dev dependencies
echo -e "${YELLOW}Installing dev dependencies...${NC}"
pip install pytest pytest-asyncio pytest-cov black isort flake8 mypy
echo -e "${GREEN}✓ Dev dependencies installed${NC}"
echo ""

# Create .env file
if [ ! -f .env ]; then
    echo -e "${YELLOW}Creating .env file...${NC}"
    cp .env.example .env
    echo -e "${GREEN}✓ .env file created${NC}"
    echo -e "${YELLOW}Please edit .env and add your API keys${NC}"
else
    echo -e "${YELLOW}.env file already exists${NC}"
fi
echo ""

# Create data directories
echo -e "${YELLOW}Creating data directories...${NC}"
mkdir -p data/{raw,processed,replay,reports}
mkdir -p logs
echo -e "${GREEN}✓ Directories created${NC}"
echo ""

# Start Docker services
echo -e "${YELLOW}Starting Docker infrastructure...${NC}"
docker-compose up -d redis nats postgres influxdb
echo -e "${GREEN}✓ Infrastructure started${NC}"
echo ""

echo -e "${GREEN}Development environment ready!${NC}"
echo ""
echo "To activate the virtual environment:"
echo "  source venv/bin/activate"
echo ""
echo "To run tests:"
echo "  pytest"
echo ""
echo "To start a service:"
echo "  python -m src.discovery.main_discovery"
