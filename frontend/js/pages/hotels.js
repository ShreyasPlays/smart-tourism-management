/* Hotel search: destination, price, stars, availability */
ListPage({
  endpoint: '/hotels',
  card: UI.hotelCard,
  emptyTitle: 'No hotels match',
  setup: async (form) => { await destinationOptions(form.destination_id); },
});
