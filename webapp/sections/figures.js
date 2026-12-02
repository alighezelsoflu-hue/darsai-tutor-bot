/* DarsAI Mini App, step 6: figures. Loaded the first time a question or a lesson has one.
 *
 * The server sends a figure as plain shapes in its own coordinates (modules/math/figures.py: paths, polygons,
 * circles, dots and short Latin labels, with the box, the size and the axes' ticks); this draws them as an SVG,
 * built with DOM calls only (createElementNS, textContent). The chat gets the same shapes as a PNG. ES5 only.
 */
(function (app) {
  "use strict";

  var SVG = "http://www.w3.org/2000/svg", MARGIN = 14;

  function node(tag, attributes, className) {
    var item = document.createElementNS(SVG, tag);
    Object.keys(attributes).forEach(function (name) { item.setAttribute(name, attributes[name]); });
    if (className) item.setAttribute("class", className);
    return item;
  }

  function draw(figure) {
    var box = figure.box, width = figure.size[0], height = figure.size[1];
    var sx = (width - 2 * MARGIN) / (box[1] - box[0]), sy = (height - 2 * MARGIN) / (box[3] - box[2]);
    function at(point) { return [MARGIN + (point[0] - box[0]) * sx, MARGIN + (box[3] - point[1]) * sy]; }
    function list(points) {
      return points.map(function (point) { var p = at(point); return p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(" ");
    }
    var svg = node("svg", { viewBox: "0 0 " + width + " " + height }, "fig");
    svg.setAttribute("aria-hidden", "true");
    if (figure.axes) {
      if (box[2] <= 0 && box[3] >= 0) {
        svg.appendChild(node("line", { x1: at([box[0], 0])[0], y1: at([0, 0])[1], x2: at([box[1], 0])[0], y2: at([0, 0])[1] }, "fig-axis"));
      }
      if (box[0] <= 0 && box[1] >= 0) {
        svg.appendChild(node("line", { x1: at([0, 0])[0], y1: at([0, box[2]])[1], x2: at([0, 0])[0], y2: at([0, box[3]])[1] }, "fig-axis"));
      }
      var ticks = figure.ticks || { x: [], y: [] }, zero = at([0, 0]);
      ticks.x.forEach(function (x) {
        var text = node("text", { x: at([x, 0])[0], y: Math.min(height - 2, Math.max(12, zero[1] + 12)), "text-anchor": "middle" }, "fig-tick");
        text.textContent = app.digits(x);
        svg.appendChild(text);
      });
      ticks.y.forEach(function (y) {
        var text = node("text", { x: Math.max(10, Math.min(width - 10, zero[0] - 4)), y: at([0, y])[1] + 4, "text-anchor": "end" }, "fig-tick");
        text.textContent = app.digits(y);
        svg.appendChild(text);
      });
    }
    figure.shapes.forEach(function (shape) {
      var p;
      if (shape.t === "path") {
        svg.appendChild(node("polyline", { points: list(shape.points) }, shape.main ? "fig-main" : shape.dash ? "fig-ink fig-dash" : "fig-ink"));
      } else if (shape.t === "poly") {
        svg.appendChild(node("polygon", { points: list(shape.points) }, shape.fill ? "fig-ink fig-fill" : "fig-ink"));
      } else if (shape.t === "circle") {
        p = at(shape.c);
        svg.appendChild(node("circle", { cx: p[0], cy: p[1], r: Math.abs(at([shape.c[0] + shape.r, 0])[0] - p[0]) }, "fig-ink"));
      } else if (shape.t === "dot") {
        p = at(shape.at);
        svg.appendChild(node("circle", { cx: p[0], cy: p[1], r: 3.5 }, "fig-dot"));
      } else if (shape.t === "text") {
        p = at(shape.at);
        var label = node("text", { x: p[0] + (shape.near ? 6 : 0), y: p[1] - (shape.near ? 6 : 0), "text-anchor": "middle" }, "fig-label");
        label.textContent = shape.text;
        svg.appendChild(label);
      }
    });
    return svg;
  }

  app.drawFigure = draw;
  app.register("figures", { render: function () {} });
})(window.DarsAI);
