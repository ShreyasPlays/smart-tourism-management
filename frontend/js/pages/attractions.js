/* Attraction exploration */
ListPage({
  endpoint: '/attractions',
  card: UI.attractionCard,
  emptyTitle: 'No attractions match',
  setup: async (form) => { await destinationOptions(form.destination_id); await categoryOptions(form.category); },
});
