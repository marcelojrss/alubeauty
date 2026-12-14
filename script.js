// ARQUIVO: script.js (Integrado com a API Flask da Alu Beauty)

// Se rodar pelo Flask (mesma origem), usa caminho relativo.
// Se abrir pelo Live Server (porta 5500), aponta automaticamente para http://localhost:5000.
const API_BASE =
  window.location.port === "5500" || window.location.protocol === "file:"
    ? "http://localhost:5000/api"
    : "/api";

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatBRL(valor) {
  return Number(valor || 0).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
  });
}

document.addEventListener("DOMContentLoaded", () => {
  // 1. Inicializa Feather Icons
  if (typeof feather !== "undefined") {
    feather.replace();
  }

  // 2. Smooth scroll para links internos
  document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
    anchor.addEventListener("click", function (e) {
      const targetId = this.getAttribute("href");
      if (!targetId || targetId === "#") return;
      const targetElement = document.querySelector(targetId);
      if (targetElement) {
        e.preventDefault();
        targetElement.scrollIntoView({ behavior: "smooth" });
      }
    });
  });

  // 3. Animações de Scroll (IntersectionObserver)
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.remove("opacity-0", "translate-y-10");
          entry.target.classList.add("opacity-100", "translate-y-0");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.1, rootMargin: "0px 0px -50px 0px" }
  );

  const elementosAnimaveis = document.querySelectorAll(
    "section h1, section h2, section p, section img, .animate-on-scroll"
  );
  elementosAnimaveis.forEach((el) => {
    el.classList.add("transition-all", "duration-700", "opacity-0", "translate-y-10");
    observer.observe(el);
  });

  // 4. Carrega Serviços dinâmicos na Home
  const servicosGrid = document.getElementById("servicos-destaque-grid");
  if (servicosGrid) {
    carregarServicosHome(servicosGrid);
  }

  // 5. Carrega Depoimentos aprovados na Home
  const depoimentosGrid = document.getElementById("depoimentos-grid");
  if (depoimentosGrid) {
    carregarDepoimentosHome(depoimentosGrid);
  }
});

async function carregarServicosHome(container) {
  try {
    const resp = await fetch(`${API_BASE}/servicos?destaque=1`);
    if (!resp.ok) return;
    const servicos = await resp.json();
    if (!servicos.length) return;

    container.innerHTML = servicos
      .map(
        (s) => `
      <div class="bg-white p-8 rounded-xl shadow-md hover:shadow-xl transition-all duration-300 border border-gray-100 flex flex-col justify-between">
        <div>
          <div class="bg-rose-100 w-16 h-16 rounded-full flex items-center justify-center mb-6">
            <i data-feather="${escapeHtml(s.icone || "feather")}" class="text-rose-500 w-8 h-8"></i>
          </div>
          <h3 class="text-xl font-semibold text-gray-800 mb-2">${escapeHtml(s.nome)}</h3>
          <p class="text-sm text-rose-600 font-medium mb-3">${formatBRL(s.preco)} • ${s.duracao_min} min</p>
          <p class="text-gray-600 mb-6">${escapeHtml(s.descricao)}</p>
        </div>
        <div class="flex justify-between items-center pt-4 border-t border-rose-50">
          <a href="pages/agendamento.html?servico_id=${s.id}" class="text-rose-600 hover:text-rose-700 font-medium flex items-center">
            Agendar
            <i data-feather="chevron-right" class="ml-1 w-5 h-5"></i>
          </a>
        </div>
      </div>`
      )
      .join("");

    if (typeof feather !== "undefined") feather.replace();
  } catch (err) {
    console.warn("API offline — mantendo cards estáticos de fallback.", err);
  }
}

async function carregarDepoimentosHome(container) {
  try {
    const resp = await fetch(`${API_BASE}/depoimentos`);
    if (!resp.ok) return;
    const depoimentos = await resp.json();
    if (!depoimentos.length) {
      container.innerHTML = `<p class="col-span-3 text-center text-gray-500">Ainda não há depoimentos publicados.</p>`;
      return;
    }

    container.innerHTML = depoimentos
      .slice(0, 6)
      .map((d) => {
        const stars = Array.from({ length: Number(d.nota || 5) })
          .map(() => `<i data-feather="star" fill="#f43f5e" stroke="none" class="w-4 h-4 inline-block"></i>`)
          .join("");
        const iniciais = escapeHtml(d.cliente_nome)
          .split(" ")
          .slice(0, 2)
          .map((p) => p[0] || "")
          .join("")
          .toUpperCase();

        return `
        <div class="bg-gray-50 p-8 rounded-xl border border-rose-100/60 flex flex-col justify-between">
          <div>
            <div class="mb-4 flex gap-1">${stars}</div>
            <p class="text-gray-600 italic mb-6">"${escapeHtml(d.comentario)}"</p>
          </div>
          <div class="flex items-center">
            <div class="w-12 h-12 rounded-full bg-rose-200 text-rose-800 font-semibold flex items-center justify-center mr-4">
              ${iniciais}
            </div>
            <div>
              <h4 class="font-medium text-gray-800">${escapeHtml(d.cliente_nome)}</h4>
              <span class="text-gray-500 text-sm">${escapeHtml(d.tempo_cliente || "Cliente verificada")}</span>
            </div>
          </div>
        </div>`;
      })
      .join("");

    if (typeof feather !== "undefined") feather.replace();
  } catch (err) {
    console.warn("Não foi possível carregar depoimentos da API.", err);
  }
}
