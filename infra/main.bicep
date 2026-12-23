// Lesson 3.3: Nexa Air's Foundry platform as code. One Foundry resource, one project, the model deployments, and the
// Foundry User role for a developer: the same pieces Lesson 1.4 made with the Azure CLI, now in one file.
//
//   az bicep build --file infra/main.bicep                       compile: catches mistakes
//   az deployment group what-if -g rg-ai103-lab --template-file infra/main.bicep --parameters foundryName=<your Foundry name>
//                                                                preview: changes nothing
//   azd provision                                                deploy it, with the Azure Developer CLI
//
// Lab 3.3 in Resources/ walks you through it. The resource types and their settings are in Microsoft Learn's template
// reference for Microsoft.CognitiveServices (API 2026-11-01).

@description('Region of the Foundry resource. Its Data Zone deployments process requests inside this region\'s data zone (Lesson 3.1).')
param location string = resourceGroup().location

@description('Globally unique name of the Foundry resource; also its custom subdomain.')
param foundryName string

@description('Name of the project inside the resource. The default is the project Lesson 1.4 made, so the file manages that one and adds no second project.')
param projectName string = 'nexa-air-lab'

@description('The model deployments: name, model, version, deployment type (SKU) and capacity in units (Lesson 3.2).')
param deployments array = [
  { name: 'gpt-5.4-mini', model: 'gpt-5.4-mini', version: '2026-03-17', sku: 'DataZoneStandard', capacity: 10 }
  { name: 'gpt-image-2.6-flare', model: 'gpt-image-2.6-flare', version: '2026-11-04', sku: 'GlobalStandard', capacity: 2 }
]

// Azure keeps one assignment per principal, role and scope. If this person already holds Foundry User on the resource
// (given by hand, as in Lesson 1.4), leave this empty, or the deployment fails with RoleAssignmentExists.
@description('Object ID of the developer who gets the Foundry User role. Leave empty to skip the role assignment.')
param developerPrincipalId string = ''

param tags object = {}

// Foundry User (formerly Azure AI User). Use the role's ID, not its name: the name changed, the ID didn't.
var foundryUserRoleId = '53ca6127-db72-4b80-b1b0-d745d6d5456d'

resource foundry 'Microsoft.CognitiveServices/accounts@2026-11-01' = {
  name: foundryName
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  tags: tags
  properties: {
    allowProjectManagement: true     // a Foundry resource that holds projects
    customSubDomainName: foundryName // needed for Microsoft Entra ID sign-in
    disableLocalAuth: true           // keyless: no API keys (Lesson 1.4)
    publicNetworkAccess: 'Enabled'   // production: 'Disabled' plus private endpoints (Lesson 3.1)
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2026-11-01' = {
  parent: foundry
  name: projectName
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {}
}

// Deploy the models one after another, and after the project: two operations at once on the same resource fail with
// RequestConflict.
@batchSize(1)
resource modelDeployments 'Microsoft.CognitiveServices/accounts/deployments@2026-11-01' = [for d in deployments: {
  parent: foundry
  name: d.name
  sku: { name: d.sku, capacity: d.capacity }
  properties: {
    model: { format: 'OpenAI', name: d.model, version: d.version }
    versionUpgradeOption: 'OnceNewDefaultVersionAvailable'
    raiPolicyName: 'Microsoft.DefaultV2'
  }
  dependsOn: [project]
}]

resource developerRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(developerPrincipalId)) {
  name: guid(foundry.id, developerPrincipalId, foundryUserRoleId)
  scope: foundry
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', foundryUserRoleId)
    principalId: developerPrincipalId
    principalType: 'User'
  }
}

output endpoint string = foundry.properties.endpoint
output projectName string = project.name
output deploymentNames array = [for (d, i) in deployments: modelDeployments[i].name]
