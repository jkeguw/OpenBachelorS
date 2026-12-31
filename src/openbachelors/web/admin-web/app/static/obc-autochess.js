// 卫戍协议辅助: the card of the admin page (系统 → 开发者) under 战斗辅助. It shows the
// running game of a player and edits its save, as tools/cheat_autochess.py does. The SPA
// is shipped without its source, so this mounts itself as a sibling of the 战斗辅助 card.
;(function () {
  "use strict";

  var API = "/admin/api/";
  var PLAYER_KEY = "obc-autochess-player";
  var STYLE_ID = "obc-autochess-style";
  var card = null;
  var view = null;
  var busy = false;
  var loaded = false;
  var timer = 0;
  var els = {};

  var CSS = [
    ".obc-ac .obc-ac-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin:0 0 8px}",
    ".obc-ac .obc-ac-row .obc-ac-field{flex:0 1 280px;min-width:180px}",
    ".obc-ac .obc-ac-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));" +
      "gap:8px 16px;margin:0 0 4px}",
    ".obc-ac .obc-ac-field{min-width:0}",
    ".obc-ac .obc-ac-line{display:flex;flex-wrap:wrap;align-items:center;gap:6px}",
    ".obc-ac .obc-ac-line .in{flex:1 1 90px;width:auto;min-width:0}",
    ".obc-ac .obc-ac-wide{grid-column:1 / -1}",
    ".obc-ac .obc-ac-bonds{display:flex;flex-wrap:wrap;gap:4px 16px;margin:4px 0 0}",
    ".obc-ac .obc-ac-bond{display:inline-flex;flex-wrap:wrap;align-items:center;gap:4px 8px}",
    ".obc-ac .obc-ac-bond b{font-weight:650}",
    ".obc-ac .obc-ac-note{margin:8px 0 0}",
  ];

  function h(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function addStyle() {
    if (document.getElementById(STYLE_ID)) return;
    var node = h("style");
    node.id = STYLE_ID;
    node.textContent = CSS.join("\n");
    document.head.appendChild(node);
  }

  function request(method, path, body) {
    var options = { method: method, credentials: "same-origin", cache: "no-store", headers: {} };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    return fetch(API + path, options).then(function (response) {
      return response.text().then(function (text) {
        var data = null;
        try { data = text ? JSON.parse(text) : null; } catch (error) { data = null; }
        if (!response.ok) {
          var detail = data && data.detail;
          if (typeof detail !== "string") detail = "请求失败（HTTP " + response.status + "）";
          var failure = new Error(detail);
          failure.status = response.status;
          throw failure;
        }
        return data;
      });
    });
  }

  function note(text, error) {
    if (!els.message) return;
    els.message.textContent = text || "";
    els.message.className = "obc-ac-note sm " + (error ? "badt" : "mut");
  }

  // A bare 404 means this process started before the autochess routes existed.
  function failureText(error) {
    if (error.status === 404 && error.message === "Not Found") {
      return "服务端尚未加载此接口，重启服务端后再刷新页面。";
    }
    return error.message;
  }

  function numberInput(bounds, value) {
    var input = h("input", "in");
    input.type = "number";
    input.inputMode = "numeric";
    if (bounds.min !== undefined) input.min = String(bounds.min);
    if (bounds.max !== undefined) input.max = String(bounds.max);
    if (value !== undefined) input.value = String(value);
    return input;
  }

  function field(label, controls, buttonText, onAction) {
    var node = h("div", "f obc-ac-field");
    node.appendChild(h("span", "lb", label));
    var line = h("div", "obc-ac-line");
    controls.forEach(function (control) { line.appendChild(control); });
    if (buttonText) {
      var button = h("button", "b compact", buttonText);
      button.type = "button";
      button.addEventListener("click", onAction);
      line.appendChild(button);
    }
    node.appendChild(line);
    return node;
  }

  function build() {
    addStyle();
    card = h("section", "card obc-ac");
    card.id = "obc-autochess";

    var head = h("div", "ch");
    head.appendChild(h("h2", "ct", "卫戍协议辅助"));
    head.appendChild(h("span", "sp"));
    els.refresh = h("button", "b compact", "刷新");
    els.refresh.type = "button";
    els.refresh.title = "重新读取存档里的对局";
    head.appendChild(els.refresh);
    card.appendChild(head);

    var row = h("div", "obc-ac-row");
    els.player = h("select", "in");
    els.player.setAttribute("aria-label", "玩家");
    row.appendChild(field("玩家", [els.player]));
    els.status = h("span", "sm mut", "");
    els.status.setAttribute("role", "status");
    row.appendChild(els.status);
    card.appendChild(row);

    els.hint = h("p", "hint",
      "改动直接写入存档，在游戏里刷新商店、拖动干员或买卖一次后客户端才会显示新状态。" +
      "金币最多 255，生命最多 32767，层数最多 999。");
    card.appendChild(els.hint);

    els.body = h("div");
    card.appendChild(els.body);

    els.summary = h("p", "sm mut");
    els.body.appendChild(els.summary);

    els.body.appendChild(h("h3", "sep", "资源"));
    var resources = h("div", "obc-ac-grid");
    els.body.appendChild(resources);
    els.coinInput = numberInput({ min: 0, max: 255 });
    resources.appendChild(field("金币（0–255）", [els.coinInput], "设为", function () {
      submit({ action: "coin", mode: "set", value: Number(els.coinInput.value) });
    }));
    els.hpInput = numberInput({ min: 1, max: 32767 });
    resources.appendChild(field("生命（1–32767）", [els.hpInput], "设为", function () {
      submit({ action: "hp", mode: "set", value: Number(els.hpInput.value) });
    }));
    els.levelSelect = h("select", "in");
    resources.appendChild(field("商店等级", [els.levelSelect], "设为", function () {
      submit({ action: "level", mode: "set", value: Number(els.levelSelect.value) });
    }));

    els.body.appendChild(h("h3", "sep", "盟约"));
    var bonds = h("div", "obc-ac-grid");
    els.body.appendChild(bonds);
    els.layersBond = h("select", "in");
    els.layersBond.setAttribute("aria-label", "盟约层数的盟约");
    els.layersBond.addEventListener("change", fillLayersInput);
    els.layersInput = numberInput({ min: 0, max: 999 });
    bonds.appendChild(field("盟约层数（0–999）", [els.layersBond, els.layersInput], "设为", function () {
      submit({ action: "layers", mode: "set", bond: els.layersBond.value, value: Number(els.layersInput.value) });
    }));
    els.spawnBond = h("select", "in");
    els.spawnBond.setAttribute("aria-label", "塞入干员的盟约");
    els.spawnCount = numberInput({ min: 1, max: 10 }, 2);
    bonds.appendChild(field("按盟约塞入备战区", [els.spawnBond, els.spawnCount], "塞入", function () {
      submit({ action: "spawn", bond: els.spawnBond.value, count: Number(els.spawnCount.value) });
    }));

    els.body.appendChild(h("h3", "sep", "干员"));
    var operators = h("div", "obc-ac-grid");
    els.body.appendChild(operators);
    els.chess = h("select", "in");
    els.chess.setAttribute("aria-label", "干员");
    els.giveCount = numberInput({ min: 1, max: 10 }, 1);
    var operatorField = field("加入干员到备战区", [els.chess, els.giveCount], "加入", function () {
      submit({ action: "give", chess: els.chess.value, count: Number(els.giveCount.value) });
    });
    operatorField.className += " obc-ac-wide";
    operators.appendChild(operatorField);

    els.body.appendChild(h("h3", "sep", "盟约状态"));
    els.bondList = h("div", "obc-ac-bonds");
    els.body.appendChild(els.bondList);

    els.message = h("p", "obc-ac-note sm mut", "");
    els.message.setAttribute("role", "status");
    els.body.appendChild(els.message);

    els.refresh.addEventListener("click", loadState);
    els.player.addEventListener("change", function () {
      try { localStorage.setItem(PLAYER_KEY, els.player.value); } catch (error) { /* private mode */ }
      loadState();
    });
  }

  function fillOperators(operators) {
    if (!operators || !operators.length) return;
    if (els.chess.dataset.count === String(operators.length)) return;
    var groups = {};
    var tiers = [];
    operators.forEach(function (row) {
      if (!(row.tier in groups)) {
        groups[row.tier] = [];
        tiers.push(row.tier);
      }
      groups[row.tier].push(row);
    });
    tiers.sort(function (a, b) { return a - b; });
    els.chess.textContent = "";
    tiers.forEach(function (tier) {
      var group = document.createElement("optgroup");
      group.label = tier + " 费";
      groups[tier].forEach(function (row) {
        var option = document.createElement("option");
        option.value = String(row.identifier);
        option.textContent = row.name;
        group.appendChild(option);
      });
      els.chess.appendChild(group);
    });
    els.chess.dataset.count = String(operators.length);
  }

  function fillBondSelect(select, bonds) {
    var keep = select.value;
    select.textContent = "";
    bonds.forEach(function (bond) {
      var option = document.createElement("option");
      option.value = bond.id;
      option.textContent = bond.name + (bond.banned ? "（禁用）" : "");
      select.appendChild(option);
    });
    if (keep && bonds.some(function (bond) { return bond.id === keep; })) select.value = keep;
  }

  function fillLevels(levels, current) {
    els.levelSelect.textContent = "";
    levels.forEach(function (level) {
      var option = document.createElement("option");
      option.value = String(level);
      option.textContent = String(level);
      els.levelSelect.appendChild(option);
    });
    els.levelSelect.value = String(current);
  }

  function fillLayersInput() {
    var run = view && view.run;
    if (!run) return;
    var selected = (run.bonds || []).filter(function (bond) { return bond.id === els.layersBond.value; })[0];
    els.layersInput.value = String(selected ? selected.layers : 0);
  }

  function renderBonds(run) {
    els.bondList.textContent = "";
    (run.bonds || []).forEach(function (bond) {
      var row = h("div", "obc-ac-bond");
      row.appendChild(h("b", "", bond.name));
      row.appendChild(h("span", bond.active ? "pill ok" : "pill off", bond.active ? "已激活" : "未激活"));
      if (bond.banned) {
        row.appendChild(h("span", "pill bad", "禁用"));
        var free = h("button", "b compact", "解除禁用");
        free.type = "button";
        free.addEventListener("click", function () { submit({ action: "unbann", bond: bond.id }); });
        row.appendChild(free);
      }
      row.appendChild(h("span", "sm mut", "在场 " + bond.count + " · 层数 " + bond.layers));
      els.bondList.appendChild(row);
    });
  }

  function render() {
    var run = view && view.run;
    if (!run) {
      els.body.hidden = true;
      els.hint.hidden = true;
      els.status.textContent = view && view.waiting
        ? "对局还没开始（等待客户端载入）。"
        : "没有进行中的对局。";
      return;
    }
    els.body.hidden = false;
    els.hint.hidden = false;
    els.status.textContent = "";
    els.summary.textContent =
      "对局 " + run.gameId + " · " + run.modeName + " · 回合 " + run.round + " · " + run.stateName +
      " · 金币 " + run.coin + " · 生命 " + run.hp + " · 商店等级 " + run.shopLevel +
      " · 可部署 " + run.maxDeployment + " · 场上 " + run.fielded + " / 备战 " + run.hand;
    els.coinInput.value = String(run.coin);
    els.hpInput.value = String(run.hp);
    fillLevels(run.levels || [], run.shopLevel);
    var bonds = run.bonds || [];
    fillBondSelect(els.layersBond, bonds);
    fillBondSelect(els.spawnBond, bonds);
    fillLayersInput();
    renderBonds(run);
  }

  function submit(payload) {
    var id = els.player.value;
    if (!id || busy || !view || !view.run) return;
    busy = true;
    note("正在保存…", false);
    request("POST", "players/" + encodeURIComponent(id) + "/autochess", payload).then(function (data) {
      busy = false;
      view = data;
      fillOperators(data.operators);
      render();
      note(data.notice || "已保存。", false);
    }).catch(function (error) {
      busy = false;
      note(failureText(error), true);
    });
  }

  function loadState() {
    var id = els.player.value;
    if (!id) {
      els.status.textContent = "没有可选的玩家。";
      return;
    }
    if (busy) return;
    busy = true;
    els.status.textContent = "读取中…";
    request("GET", "players/" + encodeURIComponent(id) + "/autochess").then(function (data) {
      busy = false;
      view = data;
      fillOperators(data.operators);
      render();
      note(data.run ? "读取完成。" : "", false);
    }).catch(function (error) {
      busy = false;
      view = null;
      render();
      note(failureText(error), true);
    });
  }

  function loadPlayers() {
    request("GET", "players").then(function (data) {
      var players = (data && data.players) || [];
      var keep = "";
      try { keep = localStorage.getItem(PLAYER_KEY) || ""; } catch (error) { keep = ""; }
      els.player.textContent = "";
      players.forEach(function (player) {
        var option = document.createElement("option");
        option.value = player.id;
        option.textContent = player.name && player.name !== player.id
          ? player.name + "（" + player.id + "）"
          : player.id;
        els.player.appendChild(option);
      });
      if (players.some(function (player) { return player.id === keep; })) els.player.value = keep;
      loadState();
    }).catch(function (error) {
      els.status.textContent = "";
      note("读取玩家列表失败：" + failureText(error), true);
    });
  }

  function assistSection() {
    var page = document.querySelector(".system-page");
    if (!page) return null;
    var children = page.children;
    for (var index = 0; index < children.length; index++) {
      var node = children[index];
      if (node.tagName !== "SECTION") continue;
      var title = node.querySelector(".ch .ct");
      if (title && title.textContent.trim() === "战斗辅助") return node;
    }
    return null;
  }

  function sync() {
    var assist = assistSection();
    if (!assist) {
      if (card && card.isConnected) card.remove();
      loaded = false;
      return;
    }
    if (!card) build();
    if (!card.isConnected) {
      assist.after(card);
      loaded = false;
    } else if (card.previousElementSibling !== assist) {
      assist.after(card);
    }
    if (!loaded) {
      loaded = true;
      els.status.textContent = "读取中…";
      loadPlayers();
    }
  }

  function start() {
    addStyle();
    new MutationObserver(function () {
      if (timer) return;
      timer = setTimeout(function () { timer = 0; sync(); }, 60);
    }).observe(document.documentElement, { childList: true, subtree: true });
    window.addEventListener("hashchange", function () { setTimeout(sync, 0); });
    sync();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
