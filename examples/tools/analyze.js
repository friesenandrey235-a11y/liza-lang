const fs = require("node:fs");
const [{vertices, edges}, start] = JSON.parse(fs.readFileSync(0, "utf8"));
if (!vertices.includes(start)) throw Error("Unknown vertex");
const seen = new Set([start]);
const queue = [start];
for (let i = 0; i < queue.length; i++) {
  for (const [a, b] of edges) {
    if (a === queue[i] && !seen.has(b)) {
      seen.add(b);
      queue.push(b);
    }
  }
}
process.stdout.write(JSON.stringify({
  reachable: vertices.filter(x => seen.has(x)),
  missing: vertices.filter(x => !seen.has(x))
}));
