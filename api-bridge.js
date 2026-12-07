(function () {
  var base = window.TRUEPRICE_API_BASE || "";
  if (base.endsWith("/")) base = base.slice(0, -1);
  var grid = document.getElementById("catalogGrid");
  var search = document.getElementById("catalogSearch");
  var status = document.createElement("div");
  status.id = "apiConnectionStatus";
  status.className = "result-card";
  status.style.fontSize = "12px";
  search.insertAdjacentElement("afterend", status);

  if (!base) {
    status.textContent = "API non collegata: catalogo dimostrativo. Configurare api-config.js dopo la pubblicazione del backend.";
    return;
  }

  function request(path, options) {
    options = options || {};
    options.headers = Object.assign({ "Content-Type": "application/json" }, options.headers || {});
    return fetch(base + path, options).then(function (response) {
      if (!response.ok) throw new Error("API TRUEPRICE: HTTP " + response.status);
      return response.json();
    });
  }
  function showError(error) {
    status.textContent = "Connessione API non disponibile: " + error.message;
  }
  function loadCatalog() {
    status.textContent = "Collegamento API TRUEPRICE in corso…";
    var params = new URLSearchParams({ brand: "Apple", page: "1", page_size: "100" });
    if (search.value.trim()) params.set("query", search.value.trim());
    request("/api/v1/products?" + params.toString()).then(function (data) {
      grid.replaceChildren();
      if (!data.items.length) grid.textContent = "Nessun modello trovato.";
      data.items.forEach(function (product) {
        var card = document.createElement("article");
        card.className = "phone";
        var title = document.createElement("h3");
        title.textContent = product.model_name;
        var desc = document.createElement("p");
        desc.textContent = product.brand + " · catalogo collegato";
        var button = document.createElement("button");
        button.type = "button";
        button.textContent = "Apri scheda";
        button.addEventListener("click", function () { loadProduct(product.id, product.model_name); });
        card.append(title, desc, button);
        grid.append(card);
      });
      status.textContent = "API collegata · " + data.count + " modelli nel catalogo.";
    }).catch(showError);
  }
  function loadProduct(id, name) {
    var detail = document.getElementById("phoneDetail");
    detail.classList.remove("hidden");
    detail.textContent = "Caricamento scheda prodotto…";
    Promise.all([
      request("/api/v1/products/" + encodeURIComponent(id)),
      request("/api/v1/products/" + encodeURIComponent(id) + "/variants")
    ]).then(function (data) {
      detail.replaceChildren();
      var title = document.createElement("h2");
      title.textContent = data[0].model_name || name;
      var intro = document.createElement("p");
      intro.className = "sub";
      intro.textContent = "Dati ricevuti dal backend TRUEPRICE. Nessuna offerta viene mostrata se non supera i controlli.";
      detail.append(title, intro);
      if (!data[1].items.length) {
        var empty = document.createElement("p");
        empty.textContent = "Varianti non ancora censite. Memoria, colore e condizione saranno aggiunti con i feed.";
        detail.append(empty);
      }
      data[1].items.forEach(function (variant) {
        var row = document.createElement("div");
        row.className = "metric";
        var label = document.createElement("span");
        label.textContent = [variant.storage_gb ? variant.storage_gb + " GB" : "Memoria n.d.", variant.color || "Colore n.d.", variant.condition].join(" · ");
        var value = document.createElement("b");
        value.textContent = "Offerte in verifica";
        row.append(label, value);
        detail.append(row);
      });
      detail.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }).catch(function (error) { detail.textContent = error.message; });
  }
  document.getElementById("openCatalog").addEventListener("click", function () {
    window.setTimeout(loadCatalog, 0);
  });
  search.addEventListener("input", function () { window.setTimeout(loadCatalog, 150); });
  document.getElementById("showResult").addEventListener("click", function () {
    var profile = {
      budget: answers[0] || "Nessun limite",
      usage: answers[1] || "Un po' di tutto",
      priority: answers[2] || "Equilibrio generale",
      condition: answers[3] || "Entrambi",
      brand: answers[4] || "Qualsiasi marca",
      camera_priority: answers[5] || "Media"
    };
    request("/api/v1/recommendations", {
      method: "POST",
      body: JSON.stringify({ profile: profile, product_ids: [] })
    }).then(function (result) {
      var panel = document.getElementById("tabPanel");
      if (panel) {
        panel.replaceChildren();
        var heading = document.createElement("b");
        heading.textContent = result.status === "offers_found" ? "Offerte ammissibili trovate" : "Nessuna offerta ammissibile";
        panel.append(heading);
        var note = document.createElement("p");
        note.className = "sub";
        note.textContent = result.message || "Risultato ricevuto dal backend.";
        panel.append(note);
        (result.recommendations || []).forEach(function (item) {
          var row = document.createElement("div");
          row.className = "metric";
          var details = document.createElement("span");
          details.textContent = item.model_name + " · " + item.storage_gb + " GB · " + item.merchant_name;
          var price = document.createElement("b");
          price.textContent = new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR" }).format(item.total_price);
          row.append(details, price);
          panel.append(row);
          var link = document.createElement("a");
          link.href = item.offer_url;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.textContent = "Apri offerta del venditore";
          panel.append(link);
        });
        if (result.recommendations && result.recommendations.length) {
          var disclaimer = document.createElement("p");
          disclaimer.className = "disclaimer";
          disclaimer.textContent = "Ordine preliminare per prezzo totale. TRUEPRICE SCORE non ancora calcolato.";
          panel.append(disclaimer);
        }
      }
      status.textContent = "API collegata · profilo SMART BUY inviato.";
    }).catch(showError);
  });
  request("/api/v1/health").then(function () {
    status.textContent = "API TRUEPRICE raggiungibile.";
  }).catch(showError);
})();
