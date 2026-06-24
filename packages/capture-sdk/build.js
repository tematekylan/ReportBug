const fs = require("fs");
const path = require("path");

const src = fs.readFileSync(path.join(__dirname, "src", "index.js"), "utf8");
const wrapped = `(function(global){${src}})(typeof window!=='undefined'?window:global);`;
fs.mkdirSync(path.join(__dirname, "dist"), { recursive: true });
fs.writeFileSync(path.join(__dirname, "dist", "reportbug-capture.js"), wrapped);
console.log("Built reportbug-capture.js");
