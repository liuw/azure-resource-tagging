targetScope = 'subscription'

@description('Function App resource ID')
param functionAppId string

resource eventGridSubscription 'Microsoft.EventGrid/eventSubscriptions@2024-06-01-preview' = {
  name: 'sub-resource-tagging'
  properties: {
    destination: {
      endpointType: 'AzureFunction'
      properties: {
        resourceId: '${functionAppId}/functions/TagCreatedBy'
        maxEventsPerBatch: 1
        preferredBatchSizeInKilobytes: 64
      }
    }
    filter: {
      includedEventTypes: [
        'Microsoft.Resources.ResourceWriteSuccess'
      ]
    }
    eventDeliverySchema: 'EventGridSchema'
  }
}
