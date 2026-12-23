// Lesson 5.3: where Foundry can reach the mock booking API and its MCP server. One container app that scales to zero,
// a small registry for its image, and a managed identity that may only pull from that registry.
// `azd up` in deploy/ creates it, in a resource group of its own (Lab 5.3 in Resources/).

param location string = resourceGroup().location

@description('The key every caller sends in the x-api-key header. Kept as a secret of the app, never an output.')
@secure()
@minLength(32)
param toolsKey string

@description('The image to run. A public placeholder until the first build is in the registry.')
param image string = 'mcr.microsoft.com/k8se/quickstart:latest'

@description('on adds the station service notices to the API (Lesson 11.1).')
@allowed([ 'off', 'on' ])
param notices string = 'off'

param tags object = {}

var suffix = uniqueString(resourceGroup().id)
var acrPullRoleId = '7f951dda-4ed3-4680-a7ca-43fe172d538d' // AcrPull

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: 'crnexaair${suffix}'
  location: location
  sku: { name: 'Basic' }
  tags: tags
  properties: { adminUserEnabled: false } // no registry password: the identity below pulls
}

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-nexa-air-tools'
  location: location
  tags: tags
}

resource pull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, identity.id, acrPullRoleId)
  scope: registry
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', acrPullRoleId)
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource environment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: 'cae-nexa-air'
  location: location
  tags: tags
  properties: {} // consumption only
}

resource app 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'ca-nexa-air-tools'
  location: location
  tags: union(tags, { 'azd-service-name': 'tools' }) // azd deploy finds the app by this tag
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${identity.id}': {} } }
  dependsOn: [ pull ]
  properties: {
    managedEnvironmentId: environment.id
    configuration: {
      ingress: { external: true, targetPort: 80, allowInsecure: false }
      registries: [ { server: registry.properties.loginServer, identity: identity.id } ]
      secrets: [ { name: 'tools-key', value: toolsKey } ]
    }
    template: {
      containers: [
        {
          name: 'tools'
          image: image
          env: [
            { name: 'NEXA_AIR_KEY', secretRef: 'tools-key' }
            { name: 'NEXA_AIR_NOTICES', value: notices }
          ]
          resources: { cpu: 1, memory: '2Gi' }
        }
      ]
      scale: { minReplicas: 0, maxReplicas: 1 } // no charge while nobody calls
    }
  }
}

output AZURE_CONTAINER_REGISTRY_ENDPOINT string = registry.properties.loginServer
output NEXA_AIR_TOOLS_URL string = 'https://${app.properties.configuration.ingress.fqdn}'
