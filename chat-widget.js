(() => {
  const knowledge = [
    {
      patterns: ["como adotar", "quero adotar", "adoção responsável", "adotar um pet"],
      response: "Para adotar, crie sua conta como adotante, encontre um pet no feed e clique em Adotar. A solicitação abre uma conversa com o tutor para vocês combinarem os próximos passos."
    },
    {
      patterns: ["requisitos", "o que preciso", "documentação", "necessário"],
      response: "Para uma adoção responsável, tenha mais de 18 anos, um ambiente adequado, disponibilidade para cuidados contínuos e confirme os requisitos específicos com o tutor ou ONG."
    },
    {
      patterns: ["ong", "abrigo", "protetor"],
      response: "Você pode encontrar ONGs e protetores na seção de ONGs. Eles podem orientar sobre adoção, vacinação, castração e doações."
    },
    {
      patterns: ["custo", "preço", "taxa", "quanto custa"],
      response: "A adoção em si costuma ser gratuita. Considere os custos contínuos, como alimentação, consultas veterinárias, vacinas, medicamentos e acessórios."
    },
    {
      patterns: ["gato", "cachorro", "pet", "animal", "porte", "filhote"],
      response: "Use os filtros de idade e porte no feed para encontrar pets compatíveis com sua rotina. Leia a descrição do anúncio e converse com o tutor antes de decidir."
    },
    {
      patterns: ["mensagem", "chat", "falar com", "conversar"],
      response: "Clique em Mensagem no anúncio ou perfil do tutor para iniciar uma conversa. Pelo chat vocês podem tirar dúvidas e organizar uma visita."
    },
    {
      patterns: ["oi", "olá", "ola", "bom dia", "boa tarde", "boa noite"],
      response: "Olá! Posso ajudar com adoção, requisitos, custos, pets disponíveis e contato com ONGs."
    }
  ];

  const findResponse = (message) => {
    const normalized = message.toLocaleLowerCase("pt-BR");
    const match = knowledge.find(item => item.patterns.some(pattern => normalized.includes(pattern)));
    return match
      ? match.response
      : "Posso ajudar com adoção, requisitos, custos, tipos de pets, ONGs e mensagens para tutores. Sobre qual desses assuntos você gostaria de saber mais?";
  };

  const addStyles = () => {
    const style = document.createElement("style");
    style.textContent = `
      .ps-ai-launcher { position:fixed; right:20px; bottom:16px; z-index:9998; display:grid; width:68px; height:64px; place-items:center; border:3px solid #fff; border-radius:48% 48% 44% 44%; color:#fff; background:linear-gradient(145deg,#f59e0b,#ea580c); box-shadow:0 8px 24px rgba(194,65,12,.35); cursor:pointer; font-size:38px; line-height:1; transition:transform .2s; }
      .ps-ai-launcher::before, .ps-ai-launcher::after { position:absolute; top:-9px; width:21px; height:26px; border-radius:75% 20% 65% 25%; background:#c2410c; content:""; z-index:-1; }
      .ps-ai-launcher::before { left:6px; transform:rotate(-22deg); }
      .ps-ai-launcher::after { right:6px; transform:scaleX(-1) rotate(-22deg); }
      .ps-ai-launcher:hover { transform:translateY(-4px) rotate(-3deg); }
      .ps-ai-help-label { position:fixed; right:98px; bottom:30px; z-index:9998; margin:0; padding:8px 12px; border-radius:999px; color:#831843; background:#fff; box-shadow:0 5px 16px rgba(136,19,55,.16); font:700 13px Inter,system-ui,sans-serif; white-space:nowrap; }
      .ps-ai-help-label::after { content:""; position:absolute; right:-6px; top:50%; width:12px; height:12px; background:#fff; transform:translateY(-50%) rotate(45deg); }
      .ps-ai-help-label span { position:relative; z-index:1; }
      .ps-ai-widget { position:fixed; right:20px; bottom:20px; z-index:9999; display:none; flex-direction:column; width:min(380px,calc(100vw - 32px)); height:min(560px,calc(100vh - 32px)); overflow:hidden; border-radius:16px; background:#fff; box-shadow:0 12px 42px rgba(15,23,42,.25); font-family:Inter,system-ui,sans-serif; }
      .ps-ai-widget.is-open { display:flex; }
      .ps-ai-header { display:flex; align-items:center; justify-content:space-between; padding:14px 16px; color:#fff; background:linear-gradient(135deg,#d946ef,#ec4899); }
      .ps-ai-title { margin:0; font-size:15px; font-weight:700; }
      .ps-ai-close, .ps-ai-send { border:0; cursor:pointer; color:#fff; background:transparent; font-size:20px; }
      .ps-ai-messages { flex:1; overflow-y:auto; padding:16px; background:#fff; }
      .ps-ai-message { max-width:82%; margin:0 0 10px; padding:10px 12px; border-radius:12px; font-size:14px; line-height:1.4; white-space:pre-wrap; }
      .ps-ai-message.assistant { background:#f1f5f9; color:#1e293b; border-bottom-left-radius:3px; }
      .ps-ai-message.user { margin-left:auto; color:#fff; background:linear-gradient(135deg,#d946ef,#ec4899); border-bottom-right-radius:3px; }
      .ps-ai-suggestions { display:flex; flex-wrap:wrap; gap:6px; padding:0 12px 12px; }
      .ps-ai-suggestion { border:1px solid #f0abfc; border-radius:999px; padding:6px 9px; color:#a21caf; background:#fdf4ff; cursor:pointer; font-size:12px; }
      .ps-ai-form { display:flex; gap:8px; padding:12px; border-top:1px solid #e2e8f0; }
      .ps-ai-input { min-width:0; flex:1; border:1px solid #cbd5e1; border-radius:8px; padding:9px 10px; font:inherit; font-size:14px; }
      .ps-ai-send { width:40px; border-radius:8px; background:#db2777; }
      @media (max-width:440px) { .ps-ai-help-label { right:92px; bottom:28px; font-size:12px; } }
    `;
    document.head.appendChild(style);
  };

  const addMessage = (messages, content, sender) => {
    const message = document.createElement("p");
    message.className = `ps-ai-message ${sender}`;
    message.textContent = content;
    messages.appendChild(message);
    messages.scrollTop = messages.scrollHeight;
  };

  const initialize = () => {
    addStyles();

    const launcher = document.createElement("button");
    launcher.type = "button";
    launcher.className = "ps-ai-launcher";
    launcher.title = "Abrir assistente canino do PetSocial";
    launcher.setAttribute("aria-label", launcher.title);
    launcher.textContent = "🐶";

    const helpLabel = document.createElement("p");
    helpLabel.className = "ps-ai-help-label";
    helpLabel.innerHTML = "<span>Precisa de ajuda?</span>";

    const widget = document.createElement("section");
    widget.className = "ps-ai-widget";
    widget.setAttribute("aria-label", "Assistente PetSocial");
    widget.innerHTML = `
      <div class="ps-ai-header">
        <h2 class="ps-ai-title">🐶 Amigo PetSocial</h2>
        <button class="ps-ai-close" type="button" aria-label="Fechar assistente">×</button>
      </div>
      <div class="ps-ai-messages" aria-live="polite"></div>
      <div class="ps-ai-suggestions">
        <button class="ps-ai-suggestion" type="button">Como adotar?</button>
        <button class="ps-ai-suggestion" type="button">Quais são os requisitos?</button>
        <button class="ps-ai-suggestion" type="button">Custos da adoção</button>
      </div>
      <form class="ps-ai-form">
        <input class="ps-ai-input" type="text" maxlength="500" placeholder="Digite sua pergunta..." aria-label="Pergunta para o assistente">
        <button class="ps-ai-send" type="submit" aria-label="Enviar pergunta">➤</button>
      </form>
    `;

    const messages = widget.querySelector(".ps-ai-messages");
    const form = widget.querySelector(".ps-ai-form");
    const input = widget.querySelector(".ps-ai-input");
    const suggestions = widget.querySelector(".ps-ai-suggestions");

    const send = (message) => {
      const question = message.trim();
      if (!question) return;
      addMessage(messages, question, "user");
      input.value = "";
      suggestions.hidden = true;
      window.setTimeout(() => addMessage(messages, findResponse(question), "assistant"), 300);
    };

    launcher.addEventListener("click", () => {
      widget.classList.add("is-open");
      launcher.hidden = true;
      helpLabel.hidden = true;
      input.focus();
    });
    widget.querySelector(".ps-ai-close").addEventListener("click", () => {
      widget.classList.remove("is-open");
      launcher.hidden = false;
      helpLabel.hidden = false;
    });
    form.addEventListener("submit", event => {
      event.preventDefault();
      send(input.value);
    });
    suggestions.addEventListener("click", event => {
      if (event.target.matches(".ps-ai-suggestion")) send(event.target.textContent);
    });

    document.body.append(helpLabel, launcher, widget);
    addMessage(messages, "Au au! Eu sou o Amigo PetSocial. Posso ajudar você a encontrar um pet, entender a adoção ou conhecer ONGs.", "assistant");
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initialize, { once: true });
  } else {
    initialize();
  }
})();
