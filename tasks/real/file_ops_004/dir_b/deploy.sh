#!/bin/bash
set -euo pipefail

echo "Building application..."
docker build -t myapp:latest .
echo "Pushing to registry..."
docker push registry.example.com/myapp:latest
echo "Deploying to kubernetes..."
kubectl apply -f k8s/
echo "Done."
