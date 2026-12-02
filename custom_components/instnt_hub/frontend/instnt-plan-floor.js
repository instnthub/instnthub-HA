// A floor of the scanned house, drawn by Floor3D (or Floor3D Pro).
//
// Floor3D loads its model without a token, so a model behind login needs a
// signed path. A signed path expires, which rules out writing one into the
// card's YAML; this card signs a fresh one every time it loads and hands
// Floor3D a config with that path. Floor3D loads the model once, on first
// render, so a few minutes is enough.
//
//   type: custom:instnt-plan-floor
//   model: cube.glb
//   engine: floor3dpro-card   # or floor3d-card
//   floor3d: {}               # passed on to Floor3D as is

const NAME = /^[a-z0-9][a-z0-9-]{0,63}\.glb$/;
const SIGN_SECONDS = 300;
const ENGINE_WAIT_MS = 10000;

class InstntPlanFloor extends HTMLElement {
  setConfig(config) {
    if (!config || !NAME.test(config.model || "")) {
      throw new Error("model: a .glb file name, such as ground-floor.glb");
    }
    this._config = config;
    this._started = false;
    this._inner = null;
    this.replaceChildren();
    if (this._hass) this._start();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._inner) this._inner.hass = hass;
    if (!this._started && this._config) this._start();
  }

  getCardSize() {
    return 6;
  }

  _start() {
    this._started = true;
    this._load().catch((err) => this._fail(err.message || String(err)));
  }

  async _load() {
    const engine = this._config.engine || "floor3dpro-card";
    const defined = customElements.whenDefined(engine);
    const timeout = new Promise((_, reject) =>
      setTimeout(() => reject(new Error(`${engine} is not installed`)), ENGINE_WAIT_MS),
    );
    await Promise.race([defined, timeout]);

    const { path } = await this._hass.callWS({
      type: "auth/sign_path",
      path: `/api/instnt_hub/house/${this._config.model}`,
      expires: SIGN_SECONDS,
    });

    // Floor3D joins `path` and `objfile`; the signature stays in `objfile`,
    // where Floor3D already strips the query before reading the extension.
    const cut = path.lastIndexOf("/") + 1;
    const inner = document.createElement(engine);
    inner.setConfig({
      ...(this._config.floor3d || {}),
      type: `custom:${engine}`,
      path: path.slice(0, cut),
      objfile: path.slice(cut),
    });
    inner.hass = this._hass;
    this._inner = inner;
    this.replaceChildren(inner);
  }

  _fail(message) {
    const card = document.createElement("ha-card");
    card.setAttribute("header", "instnt plan");
    const body = document.createElement("div");
    body.className = "card-content";
    body.textContent = message;
    card.appendChild(body);
    this.replaceChildren(card);
  }
}

if (!customElements.get("instnt-plan-floor")) {
  customElements.define("instnt-plan-floor", InstntPlanFloor);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "instnt-plan-floor",
    name: "instnt plan floor",
    description: "A floor of the scanned house, drawn by Floor3D.",
  });
}
