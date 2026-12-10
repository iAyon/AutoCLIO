# Live AWS Production Application

🌐 **Public AWS App Runner URL**: **[https://hrpjjwa3wf.us-east-1.awsapprunner.com](https://hrpjjwa3wf.us-east-1.awsapprunner.com)**
🗄️ **AWS Neptune Endpoint**: `https://columbia-library-neptune.cluster-ckj0wuc0o6zy.us-east-1.neptune.amazonaws.com:8182`
🐳 **ECR Image Repository**: `682033467946.dkr.ecr.us-east-1.amazonaws.com/autoclio:latest` (built via AWS CodeBuild project `autoclio-docker-build`)
🔐 **Admin Portal Guard**: `ADMIN_API_KEY` is enforced on `/api/admin/*` writes/deletes (`GET` reads & `/api/feedback` remain open for sandbox demos).

---

# Step-by-Step AWS Deployment Guide

This guide details how to deploy **AutoClioDS** (*CLIO Data*) onto AWS using **AWS Neptune**, **Amazon ECR**, **AWS CodeBuild**, and **AWS App Runner / ECS Fargate**.

---

## Architecture Overview

```
                      +---------------------------------------+
                      |         Route 53 / Web Browser        |
                      +---------------------------------------+
                                          |
                                          v
                      +---------------------------------------+
                      |     Application Load Balancer (ALB)   |
                      +---------------------------------------+
                                          |
                                          v
  +----------------------------------------------------------------------------------+
  |                           AWS ECS FARGATE SERVICE                                |
  |                                                                                  |
  |  +----------------------------------------------------------------------------+  |
  |  | Docker Container: AutoClioDS (Flask / Gunicorn + BAAI/bge-small-en-v1.5)     |  |
  |  +----------------------------------------------------------------------------+  |
  +----------------------------------------------------------------------------------+
                                          |
                                          v OpenCypher HTTPS Queries (Port 8182)
  +----------------------------------------------------------------------------------+
  |                                AWS NEPTUNE DB                                    |
  |                                                                                  |
  |  - Property Graph (Datasets, Libguides, Platforms, Specialists, Edges)           |
  |  - OpenCypher Engine                                                             |
  +----------------------------------------------------------------------------------+
```

---

## Phase 1: Provision AWS Neptune Graph Database

1. **Open AWS Console** -> Go to **Amazon Neptune** -> **Create Database**.
2. Settings:
   - **Database Name**: `columbia-library-neptune`
   - **Engine Version**: `>= 1.2.0.0` (OpenCypher enabled)
   - **DB Instance Class**: `db.t3.medium` (or `db.r5.large` for production)
   - **VPC**: Select your default VPC and enable IAM Database Authentication.
3. Once provisioned, copy the **Neptune Endpoint URL**:
   `https://columbia-library-neptune.cluster-ckj0wuc0o6zy.us-east-1.neptune.amazonaws.com:8182`

---

## Phase 2: Bulk Load OpenCypher Data to Neptune

1. **Create Amazon S3 Bucket**:
   ```bash
   aws s3 mb s3://columbia-library-graph-data
   ```
2. **Upload OpenCypher CSV Files**:
   ```bash
   aws s3 cp data/opencypher/ s3://columbia-library-graph-data/opencypher/ --recursive
   ```
3. **Execute Neptune Bulk Loader**:
   ```bash
   curl -X POST https://columbia-library-neptune.cluster-ckj0wuc0o6zy.us-east-1.neptune.amazonaws.com:8182/loader \
     -H 'Content-Type: application/json' \
     -d '{
           "source" : "s3://columbia-library-graph-data/opencypher/",
           "format" : "opencypher",
           "iamRoleArn" : "arn:aws:iam::YOUR_ACCOUNT_ID:role/NeptuneS3ReadRole",
           "region" : "us-east-1",
           "failOnError" : "TRUE",
           "parallelism" : "MEDIUM"
         }'
   ```

---

## Phase 3: Push Docker Image to Amazon ECR

> **Runtime Note:** `Dockerfile` installs CPU-only PyTorch + `requirements-ml.txt` (including `sentence-transformers`), caches `BAAI/bge-small-en-v1.5` during build, and runs `gunicorn --bind 0.0.0.0:5000 --workers 1 --threads 4 --timeout 120 app:app`. AWS App Runner deploys this ECR container image directly (`ServiceName: autoclio`) with `ADMIN_API_KEY` guarding `/api/admin/*` write routes.

1. **Create ECR Repository**:
   ```bash
   aws ecr create-repository --repository-name autoclio
   ```
2. **Authenticate Docker to ECR**:
   ```bash
   aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com
   ```
3. **Build & Tag Docker Image**:
   ```bash
   docker build -t autoclio .
   docker tag autoclio:latest YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/autoclio:latest
   ```
4. **Push Image to ECR**:
   ```bash
   docker push YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/autoclio:latest
   ```

---

## Phase 4: Deploy Container to AWS ECS Fargate

1. **Create ECS Task Definition**:
   - Go to **Amazon ECS** -> **Task Definitions** -> **Create new Task Definition**.
   - **Launch Type**: `Fargate`
   - **CPU / Memory**: `1 vCPU / 2 GB RAM`
   - **Container Image**: `YOUR_ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/autoclio:latest`
   - **Port Mappings**: Port `5000`
   - **Environment Variables**:
     - `NEPTUNE_ENDPOINT` = `https://YOUR-NEPTUNE-ENDPOINT:8182`
     - `REDIVIS_API_TOKEN` = `your_redivis_token_here`

2. **Run ECS Service**:
   - Create an ECS Cluster `autoclio-cluster`.
   - Launch Service using Fargate with an **Application Load Balancer (ALB)**.
   - Access the live web application on your ALB DNS URL!
