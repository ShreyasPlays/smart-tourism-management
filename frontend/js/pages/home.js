/* Home page: featured destinations, popular attractions, upcoming events */
(async () => {
  const $ = (id) => document.getElementById(id);
  ['featured', 'popular', 'events'].forEach((id) => { $(id).innerHTML = UI.loader(); });
  try {
    const [home, cats] = await Promise.all([API.get('/home'), UI.categories()]);
    $('heroChips').innerHTML = cats.slice(0, 8).map((c) =>
      `<a class="chip" href="destinations.html?category=${c.category_id}"><i class="bi bi-${c.icon}"></i>${UI.esc(c.name)}</a>`).join('');
    $('featured').innerHTML = home.featured.map(UI.destinationCard).join('') || UI.empty('No featured destinations');
    $('popular').innerHTML = home.popular_attractions.map(UI.attractionCard).join('');
    $('events').innerHTML = home.upcoming_events.map(UI.eventCard).join('') || UI.empty('No upcoming events', '', 'calendar');
    const s = home.stats;
    $('stats').innerHTML = [['geo-alt', s.destinations, 'Destinations'], ['camera', s.attractions, 'Attractions'],
      ['building', s.hotels, 'Hotels'], ['people', s.tourists, 'Happy tourists']].map(([i, v, l]) =>
      `<div class="col-6 col-md-3"><div class="kpi"><i class="bi bi-${i} text-primary"></i><div class="v">${v}</div><div class="l">${l}</div></div></div>`).join('');
  } catch (e) {
    $('featured').innerHTML = UI.errorBox(e.message);
    $('popular').innerHTML = ''; $('events').innerHTML = '';
  }
})();
