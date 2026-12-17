import { readFileSync, writeFileSync } from "node:fs";
import postcss from "postcss";

// Twenty resets form controls outside CSS layers. Promote only daisyUI's
// prefixed components, already emitted in ascending order of precedence.
const file = new URL("../src/components/daisy.css", import.meta.url);
const css = postcss.parse(readFileSync(file, "utf8"));
css.walkAtRules("layer", (layer) => {
  if (layer.params.split(".")[0] === "daisyui") {
    layer.replaceWith(...layer.nodes);
  }
});
writeFileSync(file, css.toString());
