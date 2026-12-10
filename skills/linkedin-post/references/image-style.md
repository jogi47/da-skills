# Image style

Every post has exactly one image: 1200 by 1200 pixels, uploaded as PNG (LinkedIn does not take
SVG). The series keeps one look so people recognise it; the diagram inside changes with the topic.

## Fixed parts

- Background `#f8fafc`. Text `#0f172a`, secondary text `#475569`, muted `#94a3b8`.
- Font: `Inter, 'Helvetica Neue', Arial, sans-serif`.
- Title top left at x=60, y=108, 50px bold, one line, 45 characters at most.
- Subtitle under it at y=158, 25px, one line.
- Margins of 60px on both sides.
- One dark band (`#0f172a`, white text, 20px corners) for the single rule or takeaway, near the
  bottom.
- Optional footer line at about y=1120, 20px.
- Cards are white with a 2 to 3px tinted border, 20px corners and the soft shadow from the
  template.
- Accent colours, one per lane or step: teal `#0d9488`, violet `#7c3aed`, orange `#ea580c`. Add
  blue `#2563eb` if a fourth is needed.

## The diagram

Pick the shape that fits the topic and differs from last week's:

- lanes: several actors side by side, each with its own path (week 1);
- loop: steps in a circle that repeat;
- before and after: two columns;
- gate: work flows in, a check passes or blocks it;
- stack: layers, each with one job.

## Text rules

- Smallest text 17px. Most labels 19 to 20px.
- 60 words at most in the whole image. The post carries the detail.
- Whole words, no arrows or plus signs in text; draw arrows as shapes.
- Runs of spaces collapse in SVG. Use `xml:space="preserve"` on a text element that needs them.
- Same wording rules as the post: the checker runs on the SVG too.
- No logos, product names or real screenshots.
- Labels in everyday words, three to five words each, with the same no-jargon rule as the post
  (`references/voice.md`): "B's test breaks", not "Migration changes B's tables".
