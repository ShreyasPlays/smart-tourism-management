/* Destination search: city/state search, budget, category & rating filters, sorting, pagination */
ListPage({
  endpoint: '/destinations',
  card: UI.destinationCard,
  emptyTitle: 'No destinations match',
  setup: async (form) => {
    UI.fillSelect(form.state, await API.get('/states'), null, null, 'All states');
    await categoryOptions(form.category);
  },
});
