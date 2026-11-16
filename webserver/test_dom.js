const { JSDOM } = require("jsdom");
const dom = new JSDOM(`<!DOCTYPE html><span id="x"></span>`);
dom.window.document.getElementById('x').textContent = undefined;
console.log("If undefined:", dom.window.document.getElementById('x').innerHTML);

dom.window.document.getElementById('x').textContent = null;
console.log("If null:", dom.window.document.getElementById('x').innerHTML);
