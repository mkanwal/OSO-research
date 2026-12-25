// Where each step of a task is drawn in a box: left to right by depth, wrapping onto further rows like text.
(() => {
  const PAD = 8;                                 // no step closer than this to the edge of the box
  const COLUMN = 22, ROW = 14;                   // least space between steps, across and down
  const TALLEST = 40;                            // most space between two steps of one column

  // Steps grouped by depth: the longest path from a step that builds on nothing.
  function layers(nodes) {
    const index = new Map(nodes.map(([name], i) => [name, i]));
    const depths = [];
    const depth = (i) => (depths[i] ??= Math.max(0, ...nodes[i][1].map((d) => depth(index.get(d)) + 1)));
    const out = [];
    nodes.forEach((_, i) => (out[depth(i)] ??= []).push(i));
    return out;
  }

  // Each layer as one or more columns of at most `most` steps, evenly filled.
  function columnsOf(grouped, most) {
    return grouped.flatMap((layer) => {
      const count = Math.ceil(layer.length / most);
      const size = Math.ceil(layer.length / count);
      return Array.from({ length: count }, (_, c) => layer.slice(c * size, (c + 1) * size));
    });
  }

  // The fewest rows of columns that fit the box; the spacing shrinks only if no number of rows does.
  function fit(grouped, count, width, height) {
    for (let scale = 1; ; scale *= 0.9) {
      const across = COLUMN * scale, down = ROW * scale;
      for (let rows = 1; rows <= count; rows++) {
        const tall = (height - (rows - 1) * down) / rows;
        if (tall < 0) break;
        const columns = columnsOf(grouped, Math.floor(tall / down) + 1);
        const perRow = Math.ceil(columns.length / rows);
        if ((perRow - 1) * across <= width) return { columns, perRow, down };
      }
      if (scale < 0.01) return { columns: columnsOf(grouped, 1), perRow: count, down: 0 };   // no box at all
    }
  }

  function nearest(points) {
    let gap = Infinity;
    points.forEach((p, i) => {
      for (let j = 0; j < i; j++) gap = Math.min(gap, Math.hypot(p.x - points[j].x, p.y - points[j].y));
    });
    return gap;
  }

  // nodes [[name, [names it builds on]]] -> {points: [{x, y}] in the order of nodes, rows, minGap}
  Race.layoutMap = (nodes, width, height) => {
    if (!nodes.length) return { points: [], rows: 0, minGap: Infinity };
    const inWidth = Math.max(0, width - 2 * PAD), inHeight = Math.max(0, height - 2 * PAD);
    const { columns, perRow, down } = fit(layers(nodes), nodes.length, inWidth, inHeight);
    const rows = Math.ceil(columns.length / perRow);
    const tall = (inHeight - (rows - 1) * down) / rows;
    const points = [];
    columns.forEach((column, c) => {
      const along = c % perRow, row = Math.floor(c / perRow);
      const x = perRow > 1 ? PAD + (inWidth * along) / (perRow - 1) : width / 2;
      const middle = PAD + row * (tall + down) + tall / 2;
      const step = column.length > 1 ? Math.min(TALLEST, tall / (column.length - 1)) : 0;
      column.forEach((node, j) => {
        const y = middle + (j - (column.length - 1) / 2) * step;
        points[node] = { x, y: Race.clamp(y, PAD, height - PAD) };
      });
    });
    return { points, rows, minGap: nearest(points) };
  };
})();

if (typeof module !== 'undefined') module.exports = Race;
