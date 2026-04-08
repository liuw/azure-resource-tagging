targetScope = 'subscription'

@description('Azure region for all resources')
param location string = 'eastus'

@description('Base name for all resources')
param baseName string = 'createdby-tagger'

@description('Resource group name')
param resourceGroupName string = 'rg-${baseName}'

resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: resourceGroupName
  location: location
}

module functionInfra 'modules/function.bicep' = {
  name: 'function-infra'
  scope: rg
  params: {
    location: location
    baseName: baseName
  }
}

module eventGridSubscription 'modules/eventgrid.bicep' = {
  name: 'eventgrid-subscription'
  params: {
    functionAppId: functionInfra.outputs.functionAppId
  }
}

// Assign Tag Contributor to the Function App's managed identity at subscription scope
resource tagContributorAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(subscription().id, functionInfra.outputs.functionAppPrincipalId, 'Tag Contributor')
  properties: {
    principalId: functionInfra.outputs.functionAppPrincipalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4a9ae827-6dc8-4573-8ac7-8239d42aa03f') // Tag Contributor
    principalType: 'ServicePrincipal'
  }
}

output functionAppName string = functionInfra.outputs.functionAppName
output resourceGroupName string = rg.name
