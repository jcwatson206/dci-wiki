---
title: "Purchase Order Solution - Deployment"
owner: "Crowe AI Delivery Team"
last_updated: "2025-10-06"
classification: "Internal - Confidential"
tags: ["purchase-order", "deployment", "devops", "azure"]
status: "Draft"
reviewer: "TBD"
completion: 85
code_reference:
  repo: "purchase-order-solution"
  branch: "main"
  files: ["/azure-pipelines.yml", "/Dockerfile", "/Deployment/"]
---

# Purchase Order Solution - Deployment

## Purpose

This document describes the deployment architecture, CI/CD pipeline, and operational procedures for the Purchase Order Solution. It covers both automated Azure DevOps pipeline deployments and manual deployment procedures for development and emergency scenarios.

## Context

The Purchase Order Solution is deployed as a containerized .NET 8 application on Azure Container Apps. The deployment process follows a blue-green deployment strategy with automated testing, Docker image builds, and infrastructure provisioning managed through Azure DevOps pipelines.

## Implementation

### Deployment Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      Source Control                              │
│                  (Azure DevOps Git Repo)                         │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                   CI/CD Pipeline Trigger                         │
│              (Push to main branch or manual)                     │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                      Build Stage                                 │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ 1. Restore NuGet packages                                  │ │
│  │ 2. Build .NET 8 application                                │ │
│  │ 3. Run automated tests (Docker-based)                      │ │
│  │ 4. Publish test results to Azure DevOps                    │ │
│  │ 5. Build Docker image                                      │ │
│  │ 6. Tag image with Build ID and 'latest'                    │ │
│  │ 7. Push image to Azure Container Registry                  │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                     Deploy Stage                                 │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ 1. Pull latest image from ACR                              │ │
│  │ 2. Update Azure Container App configuration                │ │
│  │ 3. Set environment variables (secrets from Key Vault)      │ │
│  │ 4. Deploy new revision                                     │ │
│  │ 5. Health check validation                                 │ │
│  │ 6. Traffic shifting (blue-green)                           │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                  Azure Container Apps                            │
│                    (Production Runtime)                          │
└─────────────────────────────────────────────────────────────────┘
```

### Environment Structure

| Environment | Purpose | Deployment Trigger | Approval Required |
|-------------|---------|-------------------|-------------------|
| **Development** | Active development and testing | Automatic on `develop` branch push | No |
| **Test/QA** | Integration testing and validation | Automatic on `main` branch push | Optional |
| **Production** | Live production system | Manual trigger or scheduled | Yes |

### Azure Resources

**Core Infrastructure:**
- **Azure Container Registry (ACR)** - Docker image storage
- **Azure Container App Environment** - Managed Kubernetes environment
- **Azure Container App** - Application runtime
- **Azure SQL Database** - Data persistence
- **Azure Blob Storage** - Document storage
- **Azure Key Vault** - Secrets management
- **Application Insights** - Monitoring and telemetry
- **Azure DevOps** - CI/CD pipeline orchestration

### CI/CD Pipeline Configuration

**Pipeline File:** `azure-pipelines.yml`

**Key Pipeline Variables:**
```yaml
variables:
  acrName: 'your-acr-service-connection'
  containerAppName: 'dci-order-entry-agent'
  resourceGroup: 'rg-dci-ai-mvp'
  imageName: 'dciorderentryagent'
  imageTag: '$(Build.BuildId)'
```

**Build Stage:**
```yaml
stages:
- stage: Build
  displayName: 'Build and Push Docker Image'
  jobs:
  - job: Build
    steps:
    - task: UseDotNet@2
      inputs:
        version: '8.x'

    - task: DotNetCoreCLI@2
      displayName: 'Restore packages'
      inputs:
        command: 'restore'

    - task: DotNetCoreCLI@2
      displayName: 'Build application'
      inputs:
        command: 'build'

    - task: Docker@2
      displayName: 'Run Docker tests'
      inputs:
        command: 'run'
        arguments: 'docker-compose up test --build'

    - task: PublishTestResults@2
      displayName: 'Publish test results'
      inputs:
        testResultsFormat: 'VSTest'
        testResultsFiles: '**/*.trx'

    - task: Docker@2
      displayName: 'Build and push image'
      inputs:
        command: 'buildAndPush'
        repository: '$(imageName)'
        dockerfile: '$(Build.SourcesDirectory)/Dockerfile'
        tags: |
          $(imageTag)
          latest
```

**Deploy Stage:**
```yaml
- stage: Deploy
  displayName: 'Deploy to Azure Container Apps'
  dependsOn: Build
  jobs:
  - deployment: DeployToProduction
    environment: 'Production'
    strategy:
      runOnce:
        deploy:
          steps:
          - task: AzureCLI@2
            displayName: 'Update Container App'
            inputs:
              azureSubscription: '$(azureSubscription)'
              scriptType: 'bash'
              scriptLocation: 'inlineScript'
              inlineScript: |
                az containerapp update \
                  --name $(containerAppName) \
                  --resource-group $(resourceGroup) \
                  --image $(acrName).azurecr.io/$(imageName):$(imageTag)
```

### Docker Configuration

**Dockerfile:**
```dockerfile
FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS base
WORKDIR /app
EXPOSE 8080
EXPOSE 8081

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY ["DCIOrderEntryAgent/DCIOrderEntryAgent.csproj", "DCIOrderEntryAgent/"]
RUN dotnet restore "DCIOrderEntryAgent/DCIOrderEntryAgent.csproj"
COPY . .
WORKDIR "/src/DCIOrderEntryAgent"
RUN dotnet build "DCIOrderEntryAgent.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "DCIOrderEntryAgent.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
COPY DCIOrderEntryAgent/Prompts ./Prompts
ENTRYPOINT ["dotnet", "DCIOrderEntryAgent.dll"]
```

**Key Dockerfile Features:**
- Multi-stage build for optimized image size
- Copies AI prompt templates into container
- Exposes ports 8080 (HTTP) and 8081 (HTTPS)
- Uses official .NET 8 runtime base image

### Environment Configuration

**Required Environment Variables:**

```bash
# Database Configuration
ConnectionStrings__DefaultConnection="Server=...;Database=DCIOrderEntry;..."

# OpenAI API Configuration
OPENAI_API_KEY="sk-..."
OPENAI_API_ENDPOINT="https://...openai.azure.com/"

# Azure Storage Configuration
AzureStorage__ConnectionString="DefaultEndpointsProtocol=https;..."
AzureStorage__ContainerName="purchase-orders"

# Application Insights (Optional)
ApplicationInsights__ConnectionString="InstrumentationKey=...;"

# Environment
ASPNETCORE_ENVIRONMENT="Production"
```

**Secret Management:**
- Secrets stored in Azure Key Vault
- Container App references secrets via Key Vault integration
- No secrets stored in source control or pipeline variables

### Deployment Procedures

#### Automated Deployment (Recommended)

**Trigger Deployment:**
1. Merge code to `main` branch
2. Pipeline automatically triggers
3. Build stage executes (build, test, push image)
4. Deploy stage awaits approval (production only)
5. Approve deployment in Azure DevOps UI
6. Container App updates with new revision

**Monitor Deployment:**
```bash
# View Container App logs
az containerapp logs show \
  --name dci-order-entry-agent \
  --resource-group rg-dci-ai-mvp \
  --follow

# Check revision status
az containerapp revision list \
  --name dci-order-entry-agent \
  --resource-group rg-dci-ai-mvp \
  --output table
```

#### Manual Deployment

**Prerequisites:**
- Azure CLI installed and authenticated
- Access to Azure Container Registry
- Appropriate Azure permissions

**Manual Deployment Script:**
```powershell
# deploy-to-azure.ps1
.\deploy-to-azure.ps1 `
  -ResourceGroupName "rg-dci-ai-mvp" `
  -ContainerAppName "dci-order-entry-agent" `
  -ContainerRegistryName "your-acr" `
  -ContainerRegistryUsername "acr-username" `
  -ContainerRegistryPassword "acr-password" `
  -OpenAIKey "your-openai-key" `
  -OpenAIEndpoint "your-openai-endpoint" `
  -Environment "your-container-app-environment"
```

**Manual Deployment Modes:**
- **Default**: Create or update Container App
- **Force Update** (`-ForceUpdate`): Force revision update
- **Recreate** (`-Recreate`): Delete and recreate Container App

### Rollback Procedures

**Automated Rollback:**
```bash
# List recent revisions
az containerapp revision list \
  --name dci-order-entry-agent \
  --resource-group rg-dci-ai-mvp \
  --output table

# Activate previous revision
az containerapp revision activate \
  --name dci-order-entry-agent \
  --resource-group rg-dci-ai-mvp \
  --revision <previous-revision-name>

# Set traffic to previous revision
az containerapp ingress traffic set \
  --name dci-order-entry-agent \
  --resource-group rg-dci-ai-mvp \
  --revision-weight <previous-revision-name>=100
```

**Rollback Decision Criteria:**
- Failed health checks
- Elevated error rates (> 5%)
- Functional regression identified
- Performance degradation (> 50% latency increase)

### Post-Deployment Validation

**Health Check Endpoints:**
```bash
# API health check
curl https://dci-order-entry-agent.azurecontainerapps.io/health

# Swagger UI (non-production only)
curl https://dci-order-entry-agent.azurecontainerapps.io/swagger
```

**Validation Checklist:**
- [ ] Application responds to health checks
- [ ] Swagger documentation loads correctly
- [ ] Test document upload succeeds
- [ ] Database connectivity confirmed
- [ ] Blob storage connectivity confirmed
- [ ] OpenAI API integration functional
- [ ] Application Insights receiving telemetry
- [ ] No elevated error rates in logs

### Monitoring and Alerting

**Application Insights Metrics:**
- Request rate and response times
- Failure rate and exceptions
- Dependency call duration (OpenAI, SQL, Blob Storage)
- Custom metrics (extraction success rate, vetting errors)

**Log Analytics Queries:**
```kusto
// Failed extraction jobs (last 24 hours)
traces
| where timestamp > ago(24h)
| where message contains "ExtractionJob" and message contains "Failed"
| summarize count() by bin(timestamp, 1h)

// Vetting error rate
customEvents
| where name == "VettingCompleted"
| extend ErrorCount = toint(customDimensions.ErrorCount)
| summarize avg(ErrorCount) by bin(timestamp, 1h)
```

**Alerts Configuration:**
- High error rate (> 5% for 5 minutes)
- Slow response time (> 2s P95 for 10 minutes)
- OpenAI API failures (> 3 in 5 minutes)
- Database connection failures

## Dependencies

### External Dependencies
- **Azure DevOps** - CI/CD pipeline
- **Azure Container Registry** - Docker image repository
- **Azure Container Apps** - Runtime platform
- **Azure Key Vault** - Secrets storage

### Required Permissions
- **Service Connection** - Azure DevOps to Azure subscription
- **ACR Pull** - Container App pulls images from ACR
- **Key Vault Secrets User** - Container App reads secrets

## Testing

### Pre-Deployment Testing
- **Unit tests**: Run in Docker during build stage
- **Integration tests**: Optional stage after build
- **Smoke tests**: Automated post-deployment validation

### Test Environments
- **Docker Compose**: Local development testing
- **Development Environment**: Integration testing
- **QA Environment**: User acceptance testing

## Maintenance Notes

### Deployment Schedule
- **Production deployments**: Tuesdays and Thursdays, 10 AM - 2 PM EST
- **Emergency hotfixes**: As needed with approval
- **Maintenance windows**: First Sunday of month, 2 AM - 6 AM EST

### Known Issues
- First cold start after deployment may take 30-60 seconds
- Large document uploads may timeout during deployment (retry mechanism)
- Revision history retention: 10 revisions (auto-cleanup)

### Performance Optimization
- **Container scaling**: Auto-scale 1-10 replicas based on CPU/memory
- **Image optimization**: Multi-stage builds reduce image size by ~60%
- **Connection pooling**: EF Core connection pooling enabled

### Future Enhancements
- Infrastructure as Code (Bicep/Terraform) for environment provisioning
- Canary deployment strategy for gradual rollout
- Automated performance regression testing
- Multi-region deployment for high availability

## References

### Related Wiki Pages
- [Overview](./Overview.md) - Solution overview
- [Architecture](./Architecture.md) - System architecture
- [Data Processing](./Data_Processing.md) - Processing pipeline
- [Validation Logic](./Validation_Logic.md) - Vetting rules

### Source Code References
- Pipeline: `purchase-order-solution/azure-pipelines.yml`
- Dockerfile: `purchase-order-solution/Dockerfile`
- Deployment Scripts: `purchase-order-solution/Deployment/`
- README: `purchase-order-solution/README.md`

### External Documentation
- [Azure Container Apps Deployment](https://docs.microsoft.com/en-us/azure/container-apps/deploy)
- [Azure DevOps Pipelines](https://docs.microsoft.com/en-us/azure/devops/pipelines/)
- [Docker Best Practices](https://docs.docker.com/develop/dev-best-practices/)

---

> **Note:** This documentation is generated from source references in the purchase-order-solution repository.
> For implementation changes, modify the code repository directly.
