/* The edition renders chapters on hash navigation. Insert the same figures used by the transcript. */
(() => {
  const main = document.getElementById('main');
  const templates = document.querySelectorAll('template[data-figure-chapter]');
  const evidence = JSON.parse(document.getElementById('guide-data').textContent).evidence;
  const courseIndex = new Map(evidence.courses.map((course, index) => [course.slug, index]));

  function showFigures() {
    const active = document.querySelector('.side a[data-ch][aria-current="true"]');
    if (!active || main.querySelector('.lesson-figure')) return;
    const paragraphs = main.querySelectorAll('.bodytext > p');
    const tails = new Map();
    for (const template of templates) {
      if (template.dataset.figureChapter !== active.dataset.ch) continue;
      const where = template.dataset.anchor;
      let anchor;
      if (where === 'course') {
        const index = courseIndex.get(template.dataset.course);
        anchor = main.querySelector(`a[href="#sources/course/${index}"]`)?.closest('li');
      } else if (where === 'note') {
        anchor = main.querySelector('.field > p');
      } else {
        anchor = paragraphs[Number(where) - 1];
      }
      if (!anchor) continue;
      const figure = template.content.firstElementChild.cloneNode(true);
      if (where === 'course') {
        anchor.querySelector('div').append(figure);
      } else {
        (tails.get(anchor) || anchor).after(figure);
        tails.set(anchor, figure);
      }
    }
  }
  showFigures();
  window.addEventListener('hashchange', showFigures);
})();
