# Experiment 6: Edge vs Cloud Microservices Deployment

## Aim
To deploy and demonstrate Edge and Cloud microservices using Kubernetes.

## Technologies Used
- Docker
- Kubernetes
- Kind
- kubectl
- HashiCorp HTTP Echo

## Implementation
1. Created a three-node Kubernetes cluster using Kind.
2. Labelled worker nodes as Edge and Cloud.
3. Created Kubernetes Deployments for both microservices.
4. Used nodeSelector to schedule each microservice on its respective node.
5. Created ClusterIP Services for communication.
6. Tested both services using temporary curl pods.

## Results
- Edge microservice successfully deployed on the Edge worker.
- Cloud microservice successfully deployed on the Cloud worker.
- Both services returned successful HTTP responses.

### Edge Response
Hello from the EDGE microservice (Mythri)

### Cloud Response
Hello from the CLOUD microservice (Mythri)

## Screenshots
See the Screenshots folder for execution evidence.
