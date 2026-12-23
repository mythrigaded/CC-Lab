# Experiment 5: Microservices Web Application and Kubernetes Resource Management

**Student Name:** Mythri Gaded

## Aim
To build and deploy a microservices-based web application using Docker and Kubernetes, and study service discovery, load balancing, resource allocation, and Pod scheduling.

## Technologies Used
- Python
- Flask
- Docker
- Kubernetes
- Kind
- kubectl

## Project Overview
The application contains two independent microservices.

1. Backend (Catalog Service): Provides product information through REST API endpoints.
2. Frontend Service: Displays the application page and sends requests to the backend to retrieve products.

The frontend communicates with the backend using the Kubernetes Service name `catalog-service`.

## Project Structure
- backend/
  - app.py
  - Dockerfile
  - requirements.txt
- frontend/
  - app.py
  - Dockerfile
  - requirements.txt
- deployment.yaml
- kind-config.yaml
- resource-test.yaml
- README.md

## Implementation
1. Developed the backend and frontend Flask applications.
2. Created separate Dockerfiles for both microservices.
3. Built Docker images named catalog:v1 and frontend:v1.
4. Created a three-node Kind cluster with one control-plane node and two worker nodes.
5. Created Kubernetes Deployments and ClusterIP Services for both microservices.
6. Used Kubernetes DNS for communication between the frontend and backend.
7. Exposed the frontend using port forwarding and tested the application.
8. Scaled the backend deployment to three replicas and inspected its Service endpoints.
9. Used a resource scheduling test Pod to demonstrate Kubernetes resource allocation and scheduling.

## Important Commands

Build Docker images:
- `docker build -t catalog:v1 ./backend`
- `docker build -t frontend:v1 ./frontend`

Create the Kind cluster:
- `kind create cluster --name microservices-lab --config kind-config.yaml`

Load images into Kind:
- `kind load docker-image catalog:v1 frontend:v1 --name microservices-lab`

Deploy the application:
- `kubectl apply -f deployment.yaml`

Verify deployments, Pods and Services:
- `kubectl get deployments`
- `kubectl get pods -o wide`
- `kubectl get services`

Access the frontend:
- `kubectl port-forward service/frontend-service 8080:80`

Scale the backend:
- `kubectl scale deployment catalog-deployment --replicas=3`
- `kubectl get endpoints catalog-service`

Test resource scheduling:
- `kubectl apply -f resource-test.yaml`
- `kubectl get pod resource-test`
- `kubectl describe pod resource-test`

## Result
The frontend and backend microservices were deployed and tested using Kubernetes. Kubernetes DNS enabled communication between the services. Backend scaling demonstrated multiple replicas, and the resource scheduling test demonstrated how Kubernetes handles Pods whose resource requests exceed available capacity.
