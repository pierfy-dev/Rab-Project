const vscode = require("vscode");
const fs = require("fs");
const path = require("path");
const yaml = require("js-yaml");

const FILE = "config.yaml";
const has = (object, key) => Object.prototype.hasOwnProperty.call(object, key);

const isObject = (value) => value && typeof value === "object";

function read(file) {
  const data = yaml.load(fs.readFileSync(file, "utf8"));
  return isObject(data) ? data : {};
}

// Walks up from the folder of the .rab file. The nearest "lang" and the
// nearest "hovers" win; other programs' config.yaml files are ignored.
function userConfig(start) {
  const config = {};
  let folder = start;
  while (true) {
    const file = path.join(folder, FILE);
    if (fs.existsSync(file)) {
      const data = read(file);
      if (!config.lang && typeof data.lang === "string") config.lang = data.lang;
      if (!config.hovers && isObject(data.hovers)) config.hovers = data.hovers;
    }
    const parent = path.dirname(folder);
    if (parent === folder) return config;
    folder = parent;
  }
}

function language(wanted) {
  let lang = String(wanted || "en").toLowerCase();
  if (lang === "auto") lang = Intl.DateTimeFormat().resolvedOptions().locale.slice(0, 2);
  return lang === "it" ? "it" : "en";
}

function provideHover(document, position) {
  const range = document.getWordRangeAtPosition(position, /[A-Za-z_]\w*|==|!=|<=|>=|\+\+|\+=|-=|&&|\|\||[-+*\/%<>=!]/);
  if (!range) return null;
  const line = document.lineAt(position.line).text;
  const comment = line.indexOf("//");
  if (comment !== -1 && position.character >= comment) return null;
  const word = document.getText(range);

  const defaults = read(path.join(__dirname, "default-config.yaml")).hovers;
  let config;
  try {
    config = userConfig(path.dirname(document.uri.fsPath));
  } catch (error) {
    return new vscode.Hover(`${FILE}: ${error.reason || error.message}`);
  }
  const lang = language(config.lang);
  const own = config.hovers && config.hovers[lang];
  const texts = Object.assign({}, defaults[lang], isObject(own) ? own : {});
  if (has(texts, word)) {
    return new vscode.Hover(new vscode.MarkdownString(String(texts[word])), range);
  }

  // Functions written in the file: show their signature.
  const signature = new RegExp(`^\\s*((?:[iu](?:8|16|32|64|128)|f16|f32|f64|bool)\\s+${word}\\s*\\([^)]*\\))`, "m");
  const found = document.getText().match(signature);
  if (!found) return null;
  const text = new vscode.MarkdownString().appendCodeblock(found[1], "rab");
  return new vscode.Hover(text, range);
}

function activate(context) {
  context.subscriptions.push(
    vscode.languages.registerHoverProvider("rab", { provideHover }));
}

module.exports = { activate };