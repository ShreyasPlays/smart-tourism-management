/* Destination detail: overview, attractions, hotels, restaurants, events, agencies, reviews */
(async () => {
  const id = +UI.params().id;
  const box = document.getElementById('detail');
  let d;
  try { d = await API.get(`/destinations/${id}`); } catch (e) { box.innerHTML = `<div class="container section">${UI.errorBox(e.message)}</div>`; return; }
  document.title = `${d.name} | Smart Tourism`;
  const area = [d.city, d.state, d.country].join(', ');
  const q = encodeURIComponent(area);
  const mapSearch = (term) => 'https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(term + ' ' + area);
  const link = (url, label) => `<a href="${UI.esc(url)}" target="_blank" rel="noopener noreferrer">${UI.esc(label)}</a>`;
  const clips = { Munnar: 'luy8bDIN28o', Jaipur: 'x1mgBe51bcQ' };
  const vlog = clips[d.city] ? 'https://www.youtube.com/watch?v=' + clips[d.city]
    : 'https://www.youtube.com/results?search_query=' + q + '+travel+vlog';
  const permit = /lakshadweep/i.test(area)
    ? 'Arrange your visitor entry permit before travel. ' + link('https://lakshadweep.gov.in/tourism/entry-permit/', 'Lakshadweep entry permits')
    : /manali/i.test(area) ? 'Driving to Rohtang Pass? Check the vehicle permit before setting out. ' + link('https://rohtangpermits.nic.in/', 'Manali permit office') : '';
  const highlights = [...d.attractions].filter(a => a.review_count > 0)
    .sort((a, b) => b.avg_rating - a.avg_rating || b.review_count - a.review_count).slice(0, 3);
  const tab = (key, label, n) => `<li class="nav-item"><button class="nav-link ${key === 'attractions' ? 'active' : ''}" data-bs-toggle="tab"
    data-bs-target="#t-${key}" type="button">${label}${n !== undefined ? ` <span class="badge text-bg-light">${n}</span>` : ''}</button></li>`;
  box.innerHTML = `
  <div class="container pt-4">${UI.cover(d.category, d.category, true)}</div>
  <div class="container section-tight">
    <div class="row g-4">
      <div class="col-lg-8">
        <h1 class="mb-1">${UI.esc(d.name)}</h1>
        <p class="text-soft mb-2"><i class="bi bi-geo-alt"></i> ${UI.esc(d.city)}, ${UI.esc(d.state)}, ${UI.esc(d.country)}</p>
        <div class="mb-3">${UI.rating(d.avg_rating, d.review_count)}</div>
        <p class="measure">${UI.esc(d.description)}</p>
        ${permit ? `<p class="alert alert-warning"><strong>Prior permission</strong> · ${permit}</p>` : ''}
        <h2 class="h5">Explore the area</h2>
        ${highlights.length ? `<ul>${highlights.map(a => `<li><a href="attraction.html?id=${a.attraction_id}">${UI.esc(a.name)}</a> · ${UI.rating(a.avg_rating, a.review_count)}<br>${UI.esc(a.description)}</li>`).join('')}</ul>` : ''}
        <p class="d-flex flex-wrap gap-3">${link(vlog, clips[d.city] ? 'Watch travel vlog' : 'Find travel vlogs')}
          ${link('https://en.wikipedia.org/wiki/Special:Search?search=' + encodeURIComponent(d.city), 'Wikipedia guide')}
          ${link('https://www.google.com/search?tbm=isch&q=' + q, 'Google Images')}</p>
        <p class="small text-soft"><strong>Local charges to check</strong> · Ask your operator about parking, entry fees, transfers and peak-season surcharges before paying. Add quoted extras to your trip budget.</p>
      </div>
      <div class="col-lg-4"><div class="panel panel-pad">
        <dl class="kv mb-3"><dt>Best time</dt><dd>${UI.esc(d.best_time_to_visit || '-')}</dd>
          <dt>Daily cost</dt><dd>${UI.money(d.avg_daily_cost)} per person</dd>
          <dt>Popularity</dt><dd>${d.popularity_score}/100</dd>
          <dt>Theme</dt><dd>${UI.esc(d.category)}</dd></dl>
        <a class="btn btn-primary w-100 mb-2" href="trip-planner.html?destination_id=${d.destination_id}"><i class="bi bi-plus-lg"></i> Plan a trip here</a>
        <a class="btn btn-ghost w-100" href="recommendations.html?destination_id=${d.destination_id}"><i class="bi bi-stars"></i> Smart plan for this place</a>
      </div></div>
    </div>
    <ul class="nav nav-tabs mt-4" role="tablist">
      ${tab('attractions', 'Attractions', d.attractions.length)}${tab('hotels', 'Hotels', d.hotels.length)}
      ${tab('restaurants', 'Restaurants', d.restaurants.length)}${tab('events', 'Events', d.events.length)}
      ${tab('agencies', 'Travel agencies', d.agencies.length)}${tab('reviews', 'Reviews')}
    </ul>
    <div class="tab-content pt-3">
      <div class="tab-pane fade show active" id="t-attractions"><div class="row g-3">${d.attractions.map((a) => UI.attractionCard({ ...a, destination: d.name })).join('') || UI.empty('No attractions listed')}</div></div>
      <div class="tab-pane fade" id="t-hotels"><div class="row g-3">${d.hotels.map((h) => UI.hotelCard({ ...h, destination: d.name })).join('') || UI.empty('No hotels listed')}</div></div>
      <div class="tab-pane fade" id="t-restaurants"><div class="row g-3">${d.restaurants.map((r) => UI.restaurantCard({ ...r, destination: d.name })).join('') || UI.empty('No restaurants listed')}</div></div>
      <div class="tab-pane fade" id="t-events"><div class="row g-3">${d.events.map((e) => UI.eventCard({ ...e, destination: d.name, city: d.city })).join('') || UI.empty('No upcoming events', '', 'calendar')}</div></div>
      <div class="tab-pane fade" id="t-agencies">${d.agencies.length ? `<div class="table-responsive panel"><table class="table mb-0">
        <thead><tr><th>Agency</th><th>Rating</th><th>Package length</th><th class="text-end">Price / person / day</th></tr></thead><tbody>
        ${d.agencies.map((a) => `<tr><td><button type="button" class="btn btn-link p-0 fw-semibold text-decoration-none text-start" data-agency-id="${a.agency_id}">${UI.esc(a.name)} <i class="bi bi-info-circle small text-primary"></i></button></td><td>${UI.rating(a.rating)}</td><td>${a.min_days}-${a.max_days} days</td><td class="text-end">${UI.money(a.price_per_day)}</td></tr>`).join('')}
        </tbody></table></div><p class="text-soft small mt-2">The best agency for your exact dates and budget is chosen on the trip and recommendation pages.</p>` : UI.empty('No agencies cover this destination', '', 'briefcase')}</div>
      <div class="tab-pane fade" id="t-reviews"><div id="reviews"></div></div>
    </div>
  </div>`;
  UI.reviews(document.getElementById('reviews'), 'DESTINATION', id);
  for (const kind of ['agencies', 'reviews']) {
    const agencies = kind === 'agencies';
    const panel = document.getElementById('t-' + kind);
    panel.insertAdjacentHTML('beforeend', `<section class="panel panel-pad mt-3"><h3 class="h5">${agencies ? 'Online travel agencies' : 'Online reviews of nearby attractions'}</h3>
      ${agencies ? '<p>Compare packages from <a href="https://www.thomascook.in/holidays/india-tour-packages">Thomas Cook India</a> and <a href="https://www.sotc.in/india-tour-packages">SOTC</a>.</p>' : ''}
      <button class="btn btn-outline-primary me-2" type="button">Load Google Maps ${agencies ? 'agencies' : 'reviews'}</button>
      ${link(mapSearch(agencies ? 'travel agencies' : 'tourist attractions'), 'Browse on Google Maps')}
      <div aria-live="polite" class="mt-2"></div></section>`);
    const section = panel.lastElementChild;
    const button = section.querySelector('button');
    const output = section.lastElementChild;
    const source = (url, label) => /^https:\/\//i.test(url || '') ? link(url, label) : UI.esc(label);
    button.onclick = async () => {
      button.disabled = true;
      output.textContent = 'Loading from Google Maps…';
      try {
        const result = await API.get(`/destinations/${id}/online/${kind}`);
        output.innerHTML = result.places.map(p => {
          const reviews = (p.reviews || []).slice(0, 2).map(r => `<blockquote class="mt-2">${UI.esc(r.text?.text)}
            <footer>${source(r.authorAttribution?.uri, r.authorAttribution?.displayName || 'Google Maps contributor')} · ${UI.esc(r.rating)} / 5</footer></blockquote>`).join('');
          const credits = (p.attributions || []).map(a => source(a.providerUri, a.provider)).join(', ');
          return `<article class="border-top py-2"><strong>${source(p.googleMapsUri, p.displayName?.text)}</strong>
            · ${p.rating ? UI.esc(p.rating) + ' / 5 (' + UI.esc(p.userRatingCount || 0) + ' ratings)' : 'Unrated'}
            ${reviews}<small>Google Maps ${credits}</small></article>`;
        }).join('') || (result.status === 'ok' ? 'No matching places found.' : 'Live results are unavailable. Browse Google Maps using the link above.');
      } catch (e) { output.textContent = e.message; }
      finally { button.disabled = false; }
    };
  }
})();
