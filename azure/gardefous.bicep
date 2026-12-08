// AuroraCast · garde-fous financiers, déployés AVANT toute ressource de calcul (retour TP3, § 9).
//
//   groupe d'action ag-auroracast   destinataire des alertes (e-mail), vérifié par le script
//   budget mensuel (si l'offre l'accepte)   alertes à 50, 80 et 100 % du montant
//
// Azure for Students : Cost Management peut refuser la création d'un budget. Le script tente alors
// la création, constate le refus (message conservé) et déploie le groupe d'action seul. La vraie
// protection de cette offre reste la limite de dépense (spendingLimit = On, vérifiée par G3) :
// crédit épuisé = abonnement désactivé, sans facturation. Un budget prévient, il n'arrête rien.

targetScope = 'resourceGroup'

@description('Adresse e-mail des alertes et du budget')
param alertEmail string

@description('Fin prévue, écrite en étiquette')
param expireLe string = '2027-10-30'

@description('Propriétaire, écrit en étiquette')
param proprietaire string = 'elodie'

@description('Tenter la création du budget (refusée par certaines offres)')
param deployBudget bool = true

@description('Budget mensuel, dans la devise de facturation')
param budgetAmount int = 10

@description('Premier jour du mois de départ du budget (AAAA-MM-01)')
param budgetStart string = '${utcNow('yyyy-MM')}-01'

var tags = { projet: 'auroracast', tp: 'tp3', proprietaire: proprietaire, 'expire-le': expireLe }

resource actionGroup 'Microsoft.Insights/actionGroups@2023-01-01' = {
  name: 'ag-auroracast'
  location: 'global'
  tags: tags
  properties: {
    groupShortName: 'auroracast'
    enabled: true
    emailReceivers: [ { name: 'responsable', emailAddress: alertEmail, useCommonAlertSchema: true } ]
  }
}

resource budget 'Microsoft.Consumption/budgets@2023-11-01' = if (deployBudget) {
  name: 'budget-auroracast'
  properties: {
    category: 'Cost'
    amount: budgetAmount
    timeGrain: 'Monthly'
    timePeriod: { startDate: budgetStart }
    notifications: {
      reel50: { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 50, thresholdType: 'Actual', contactEmails: [ alertEmail ], contactGroups: [ actionGroup.id ] }
      reel80: { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 80, thresholdType: 'Actual', contactEmails: [ alertEmail ], contactGroups: [ actionGroup.id ] }
      reel100: { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 100, thresholdType: 'Actual', contactEmails: [ alertEmail ], contactGroups: [ actionGroup.id ] }
    }
  }
}

output actionGroupId string = actionGroup.id
