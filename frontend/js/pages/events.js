/* Upcoming event search */
ListPage({
  endpoint: '/events',
  card: UI.eventCard,
  perPage: 10,
  emptyTitle: 'No upcoming events match',
  setup: async (form) => {
    await destinationOptions(form.destination_id);
    await categoryOptions(form.category, 'All types');
    form.from.min = UI.isoDate();
  },
});
