// Passages round (2026-12-18): passage data and small parts shared by passage-pick, passage-result and passage-progress.
// Review index: docs/design/passages-review-1.md. Texts: docs/research/extra-passages.md.
window.PASSAGES = [
  { id: 'rainbow', name: 'Rainbow', icon: 'rainbow', n: 7,
    text: 'When the sunlight strikes raindrops in the air, they act as a prism and form a rainbow. The rainbow is a division of white light into many beautiful colors. These take the shape of a long round arch, with its path high above, and its two ends apparently beyond the horizon. There is, according to legend, a boiling pot of gold at one end. People look, but no one ever finds it. When a man looks for something beyond his reach, his friends say he is looking for the pot of gold at the end of the rainbow.' },
  { id: 'wind', name: 'North Wind', icon: 'wind', n: 2,
    text: 'The North Wind and the Sun disputed as to which was the most powerful, and agreed that he should be declared the victor who could first strip a wayfaring man of his clothes. The North Wind first tried his power and blew with all his might, but the keener his blasts, the closer the Traveler wrapped his cloak around him, until at last, resigning all hope of victory, the Wind called upon the Sun to see what he could do. The Sun suddenly shone out with all his warmth. The Traveler no sooner felt his genial rays than he took off one garment after another, and at last, fairly overcome with heat, undressed and bathed in a stream that lay in his path.' },
  { id: 'bakery', name: 'Bakery', icon: 'croissant', n: 0,
    text: 'Every Sunday morning we walk to the small bakery at the end of our street. The bakers start work long before sunrise. They set out soft rolls, warm loaves and sweet buns with sugar on top. We always look at the cakes first, but we usually choose bread. The owner says the secret is patience: good dough needs time to rise. Last spring we learned to bake our own, and the whole house smelled of yeast and butter. It was messy, and the oven was far too hot, but we would gladly do it again soon.' },
  { id: 'storm', name: 'Storm', icon: 'cloud-rain-wind', n: 0,
    text: 'Last summer a sudden storm swept across the bay. At first the sky was calm and blue, and a few boats sailed past the rocks. Then the wind rose, the sea turned grey, and heavy rain began to fall. People on the beach gathered their towels and ran for shelter. From the window of a small cafe we could see the waves crash against the old stone wall. Within an hour the clouds had passed, the sun came out, and the sand looked clean and smooth. Children took their buckets back to look for shells, as if nothing had happened.' },
];
window.P = (id) => PASSAGES.find((p) => p.id === id);
// The passage mark: icon in a tinted square, the one visual that names a text everywhere (picker, result, chart, list).
window.pmark = (id, size) => { const p = P(id); size = size || 28; return `<span class="pmark pm-${id}" style="width:${size}px;height:${size}px" aria-hidden="true">${icon(p.icon, Math.round(size * 0.6))}</span>`; };
// "Not compared · Different text": two marks with a not-equal sign between them.
window.difftext = (a, b) => `<span class="difftext">${pmark(a, 22)}<span class="ne" aria-hidden="true">${icon('equal-not', 16)}</span>${pmark(b, 22)}<span><b>Not compared</b> · Different text</span></span>`;
