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

module roleAssignment 'modules/roleassignment.bicep' = {
  name: 'role-assignment'
  params: {
    principalId: functionInfra.outputs.functionAppPrincipalId
  }
}

output functionAppName string = functionInfra.outputs.functionAppName
output resourceGroupName string = rg.name
