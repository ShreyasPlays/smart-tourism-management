/* Restaurant discovery & filtering */
let cuisinesFilled = false;
ListPage({
  endpoint: '/restaurants',
  card: UI.restaurantCard,
  emptyTitle: 'No restaurants match',
  setup: async (form) => { await destinationOptions(form.destination_id, 'All locations'); },
  after: (data, form) => {
    if (cuisinesFilled) return;
    const keep = UI.params().cuisine || '';
    UI.fillSelect(form.cuisine, data.cuisines, null, null, 'Any cuisine');
    form.cuisine.value = keep;
    cuisinesFilled = true;
  },
});
