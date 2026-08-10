<!-- Assistente Virtual PetSocial - Adicione isto antes de </body> em cada página HTML -->
<script>
  // Inject chat widget iframe
  (function() {
    const chatContainer = document.createElement('div');
    chatContainer.id = 'petsocial-chat-container';
    document.body.appendChild(chatContainer);

    const style = document.createElement('style');
    style.textContent = `
      .float-button {
        position: fixed;
        bottom: 20px;
        right: 20px;
        width: 60px;
        height: 60px;
        background: linear-gradient(135deg, #d946ef, #ec4899);
        border: none;
        border-radius: 50%;
        color: white;
        font-size: 28px;
        cursor: pointer;
        box-shadow: 0 4px 20px rgba(217, 70, 239, 0.4);
        display: flex;
        align-items: center;
        justify-content: center;
        animation: bounce 2s infinite;
        z-index: 9998;
        transition: transform 0.2s;
      }

      @keyframes bounce {
        0%, 100% { transform: translateY(0); }
        50% { transform: translateY(-10px); }
      }

      .float-button:hover {
        transform: scale(1.1);
      }

      .chat-widget {
        position: fixed;
        bottom: 20px;
        right: 20px;
        width: 380px;
        height: 600px;
        background: white;
        border-radius: 16px;
        box-shadow: 0 10px 40px rgba(0, 0, 0, 0.15);
        display: flex;
        flex-direction: column;
        z-index: 9999;
        animation: slideIn 0.4s ease both;
        max-height: 90vh;
      }

      @keyframes slideIn {
        from {
          transform: translateY(100px);
          opacity: 0;
        }
        to {
          transform: translateY(0);
          opacity: 1;
        }
      }

      .chat-header {
        background: linear-gradient(135deg, #d946ef 0%, #ec4899 50%, #f43f5e 100%);
        color: white;
        padding: 16px;
        border-radius: 16px 16px 0 0;
        display: flex;
        justify-content: space-between;
        align-items: center;
        cursor: pointer;
      }

      .chat-header h2 {
        font-size: 16px;
        font-weight: 700;
        margin: 0;
      }

      .chat-header button {
        background: rgba(255,255,255,0.2);
        border: none;
        color: white;
        width: 32px;
        height: 32px;
        border-radius: 8px;
        cursor: pointer;
        font-size: 18px;
        transition: background 0.2s;
      }

      .chat-header button:hover {
        background: rgba(255,255,255,0.3);
      }

      .chat-messages {
        flex: 1;
        overflow-y: auto;
        padding: 16px;
        display: flex;
        flex-direction: column;
        gap: 12px;
      }

      .message {
        display: flex;
        gap: 8px;
        animation: fadeIn 0.3s ease;
      }

      .message.user {
        justify-content: flex-end;
      }

      @keyframes fadeIn {
        from {
          opacity: 0;
          transform: translateY(10px);
        }
        to {
          opacity: 1;
          transform: translateY(0);
        }
      }

      .message-content {
        max-width: 70%;
        padding: 10px 14px;
        border-radius: 12px;
        font-size: 14px;
        line-height: 1.4;
        word-wrap: break-word;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      }

      .message.assistant .message-content {
        background: #f1f5f9;
        color: #1e293b;
      }

      .message.user .message-content {
        background: linear-gradient(135deg, #d946ef, #ec4899);
        color: white;
      }

      .chat-input-area {
        padding: 12px;
        border-top: 1px solid #e2e8f0;
        display: flex;
        gap: 8px;
      }

      .chat-input-area input {
        flex: 1;
        padding: 10px 12px;
        border: 1px solid #cbd5e1;
        border-radius: 8px;
        font-size: 14px;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      }

      .chat-input-area input:focus {
        outline: none;
        border-color: #d946ef;
      }

      .chat-input-area button {
        background: linear-gradient(135deg, #d946ef, #ec4899);
        color: white;
        border: none;
        width: 40px;
        height: 40px;
        border-radius: 8px;
        cursor: pointer;
        font-size: 18px;
        transition: transform 0.2s;
      }

      .chat-input-area button:hover {
        transform: scale(1.05);
      }

      .typing-indicator {
        display: flex;
        gap: 4px;
        padding: 10px 14px;
      }

      .typing-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: #94a3b8;
        animation: typing 1.4s infinite;
      }

      .typing-dot:nth-child(2) { animation-delay: 0.2s; }
      .typing-dot:nth-child(3) { animation-delay: 0.4s; }

      @keyframes typing {
        0%, 60%, 100% { transform: translateY(0); opacity: 0.5; }
        30% { transform: translateY(-8px); opacity: 1; }
      }

      .suggested-questions {
        padding: 12px;
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
      }

      .suggested-btn {
        background: #f1f5f9;
        border: 1px solid #cbd5e1;
        padding: 6px 12px;
        border-radius: 20px;
        font-size: 12px;
        cursor: pointer;
        transition: all 0.2s;
        color: #64748b;
        font-weight: 500;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      }

      .suggested-btn:hover {
        background: #e2e8f0;
      }

      @media (max-width: 480px) {
        .chat-widget {
          width: 100vw;
          height: 100vh;
          border-radius: 0;
          bottom: 0;
          right: 0;
        }
      }
    `;
    document.head.appendChild(style);

    // Create chat widget HTML
    chatContainer.innerHTML = `
      <div class="float-button" id="floatBtn" onclick="window.petSocialChat.toggle()" title="Assistente PetSocial">
        🤖
      </div>
      <div class="chat-widget" id="chatWidget" style="display: none;">
        <div class="chat-header" onclick="window.petSocialChat.toggleMinimize()">
          <h2>🐾 Assistente PetSocial</h2>
          <button onclick="window.petSocialChat.close(event)">✕</button>
        </div>
        <div class="chat-messages" id="chatMessages">
          <div class="message assistant">
            <div class="message-content">
              Olá! 👋 Sou seu assistente virtual do PetSocial. Como posso ajudar você hoje? Tenho respostas sobre adoção, pets, ONGs e muito mais!
            </div>
          </div>
        </div>
        <div class="suggested-questions" id="suggestedQuestions">
          <button class="suggested-btn" onclick="window.petSocialChat.sendQuestion('Como adotar um pet?')">Como adotar?</button>
          <button class="suggested-btn" onclick="window.petSocialChat.sendQuestion('Quais tipos de pets há?')">Tipos de pets</button>
          <button class="suggested-btn" onclick="window.petSocialChat.sendQuestion('Preciso de uma ONG perto de mim')">Encontrar ONG</button>
          <button class="suggested-btn" onclick="window.petSocialChat.sendQuestion('Quanto custa adotar?')">Custos</button>
        </div>
        <div class="chat-input-area">
          <input type="text" id="chatInput" placeholder="Digite sua pergunta..." onkeypress="window.petSocialChat.handleKeyPress(event)">
          <button id="sendBtn" onclick="window.petSocialChat.sendMessage()">📨</button>
        </div>
      </div>
    `;

    // Chat logic
    window.petSocialChat = {
      knowledge: {
        adocao: {
          patterns: ['como adotar', 'adotar um pet', 'processo de adoção', 'quero adotar', 'adoção responsável'],
          response: 'Para adotar um pet no PetSocial:\n\n1️⃣ Crie sua conta como Adotante\n2️⃣ Browse nos pets disponíveis na galeria\n3️⃣ Clique em "Quero Adotar" para entrar em contato com o tutor\n4️⃣ Converse com o tutor pelo chat\n5️⃣ Se aprovado, finalize a adoção!\n\nDica: Verifique a compatibilidade (idade, porte, características do pet) e leia as histórias de sucesso para inspiração!'
        },
        requisitos: {
          patterns: ['requisitos', 'o que preciso', 'documentação', 'exigências', 'necessário'],
          response: 'Requisitos básicos para adotar:\n\n✅ Ser maior de 18 anos\n✅ Ter comprovante de endereço\n✅ Espaço adequado para o pet\n✅ Responsabilidade e dedicação\n✅ Disposição de fazer acompanhamento\n\nAlguns tutores podem exigir visitação prévia. Tudo para garantir o bem-estar do animal! 🐾'
        },
        tipos_pets: {
          patterns: ['tipos de pets', 'que pets tem', 'quais animais', 'cachorros', 'gatos', 'outros animais', 'raças'],
          response: 'No PetSocial você encontra:\n\n🐶 Cachorros (várias raças e tamanhos)\n🐱 Gatos (desde filhotes até adultos)\n🐰 Coelhos e pequenos roedores\n🦜 Aves\n🐢 Répteis e outros\n\nCada pet tem informações sobre:\n📋 Idade (filhote/adulto)\n📏 Porte (pequeno/médio/grande)\n❤️ Personalidade\n🏥 Saúde\n🎯 Status de adoção'
        },
        custos: {
          patterns: ['quanto custa', 'preço', 'valor', 'taxa', 'gratuito', 'custo'],
          response: 'Adotar no PetSocial é FREE! 🎉\n\n🆓 Sem taxa de adoção\n🆓 Sem custos ocultos\n🆓 Sem intermediários\n\nO que você pode ter:\n💉 Vacinas em dia (custo do tutor)\n📋 Documentação (certificado de adoção)\n\nAlgumas ONGs pedem contribuição voluntária para ações sociais, mas não é obrigatório.'
        },
        ongs: {
          patterns: ['ong', 'organizações', 'institutos', 'abrigos', 'ong perto', 'contato ong'],
          response: 'Procurando uma ONG?\n\n🏥 Visite a seção de ONGs no PetSocial!\n\nLá você encontra:\n📍 ONGs mapeadas por estado\n📞 Contatos e Instagram\n⭐ Avaliações de usuários\n📊 Estatísticas de adoções\n\nCada ONG tem seu perfil com histórias de sucesso e como contribuir!'
        },
        historias: {
          patterns: ['histórias', 'sucesso', 'antes e depois', 'adoções bem-sucedidas', 'inspirar'],
          response: '✨ Histórias de Sucesso são incríveis!\n\nNa galeria você vê:\n📸 Fotos antes e depois dos pets\n💕 Histórias emocionantes de adoção\n📝 Depoimentos de adotantes\n❤️ Possibilidade de compartilhar a sua!\n\nVá para "Histórias de Sucesso" no menu principal e inspire-se! 🐾'
        },
        perfil: {
          patterns: ['perfil', 'criar conta', 'registrar', 'login', 'meu perfil', 'cadastro'],
          response: 'Criando sua conta no PetSocial:\n\n👤 Escolha seu tipo:\n  • Adotante: quer adotar um pet\n  • Tutor: tem pets para adoção\n  • ONG: organização de proteção\n\n📝 Preencha seu nome e preferências\n🔐 Pode usar Google Sign-In para facilitar\n💾 Seus dados são salvos localmente\n\nPronto! Você está dentro! 🎉'
        },
        chat: {
          patterns: ['chat', 'mensagem', 'conversar', 'comunicação', 'falar com tutor'],
          response: 'Chat com Tutores:\n\n💬 Depois que você clica "Quero Adotar":\n1. Uma sala de chat abre entre você e o tutor\n2. Você pode fazer perguntas sobre o pet\n3. Combine visitas e detalhes\n4. Finalize a adoção!\n\n⚠️ Nota: O chat é visível APÓS fazer login. É para garantir contatos reais e seguros!'
        },
        compartilhar: {
          patterns: ['compartilhar', 'redes sociais', 'convite', 'amigos', 'social'],
          response: 'Compartilhe seu amor pelos pets! 🐾\n\n📱 Você pode:\n• Compartilhar perfis de pets interessantes\n• Divulgar histórias de sucesso em redes sociais\n• Indicar o PetSocial para amigos\n• Reação ❤️ em histórias favoritas\n\nCada compartilhamento ajuda mais pets a encontrar lar!'
        },
        feedback: {
          patterns: ['sugestão', 'problema', 'bug', 'feedback', 'melhorar', 'reclamação'],
          response: 'Seu feedback é importante! 💡\n\nTemos uma seção dedicada para:\n✉️ Sugestões de melhorias\n🐛 Reportar problemas\n💬 Comentários gerais\n\nAcessível em "Alterações" na página principal. Sua opinião nos ajuda a evoluir! 🚀'
        },
        saudacao: {
          patterns: ['oi', 'olá', 'opa', 'e aí', 'tudo bem'],
          response: 'Oi! 👋 Tudo bem?\n\nSou seu assistente virtual aqui do PetSocial. Posso ajudar com dúvidas sobre:\n🐾 Como adotar\n📋 Tipos de pets\n💰 Custos\n🏥 ONGs\n✨ Histórias de sucesso\n...e muito mais!\n\nO que você gostaria de saber?'
        },
        padrao: {
          response: 'Ótima pergunta! 🤔\n\nAinda não tenho informação específica sobre isso, mas posso ajudar com:\n• Como adotar um pet\n• Tipos de animais disponíveis\n• ONGs cadastradas\n• Histórias de sucesso\n• Como funciona o chat\n• Custos de adoção\n\nQuer saber mais sobre algum desses temas?'
        }
      },
      isTyping: false,
      isMinimized: false,

      toggle() {
        const widget = document.getElementById('chatWidget');
        const floatBtn = document.getElementById('floatBtn');
        widget.style.display = widget.style.display === 'none' ? 'flex' : 'none';
        floatBtn.style.display = widget.style.display === 'none' ? 'flex' : 'none';
      },

      close(e) {
        e.stopPropagation();
        document.getElementById('chatWidget').style.display = 'none';
        document.getElementById('floatBtn').style.display = 'flex';
      },

      toggleMinimize() {
        this.isMinimized = !this.isMinimized;
        const messages = document.getElementById('chatMessages');
        const suggestedQuestions = document.getElementById('suggestedQuestions');
        const inputArea = document.querySelector('.chat-input-area');
        
        if (this.isMinimized) {
          messages.style.display = 'none';
          suggestedQuestions.style.display = 'none';
          inputArea.style.display = 'none';
        } else {
          messages.style.display = 'flex';
          suggestedQuestions.style.display = 'flex';
          inputArea.style.display = 'flex';
          messages.scrollTop = messages.scrollHeight;
        }
      },

      findResponse(userMessage) {
        const lowerMsg = userMessage.toLowerCase();
        for (const [key, data] of Object.entries(this.knowledge)) {
          if (data.patterns) {
            for (const pattern of data.patterns) {
              if (lowerMsg.includes(pattern)) {
                return data.response;
              }
            }
          }
        }
        return this.knowledge.padrao.response;
      },

      addMessage(content, sender) {
        const messagesDiv = document.getElementById('chatMessages');
        const messageEl = document.createElement('div');
        messageEl.className = `message ${sender}`;
        messageEl.innerHTML = `<div class="message-content">${content}</div>`;
        messagesDiv.appendChild(messageEl);
        messagesDiv.scrollTop = messagesDiv.scrollHeight;
      },

      showTyping() {
        const messagesDiv = document.getElementById('chatMessages');
        const typingEl = document.createElement('div');
        typingEl.id = 'typingIndicator';
        typingEl.className = 'message assistant';
        typingEl.innerHTML = '<div class="typing-indicator"><div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div></div>';
        messagesDiv.appendChild(typingEl);
        messagesDiv.scrollTop = messagesDiv.scrollHeight;
      },

      removeTyping() {
        const typing = document.getElementById('typingIndicator');
        if (typing) typing.remove();
      },

      sendMessage() {
        const input = document.getElementById('chatInput');
        const message = input.value.trim();
        
        if (!message || this.isTyping) return;
        
        input.value = '';
        this.addMessage(message, 'user');
        
        document.getElementById('suggestedQuestions').style.display = 'none';
        this.isTyping = true;
        
        this.showTyping();
        
        setTimeout(() => {
          this.removeTyping();
          const response = this.findResponse(message);
          this.addMessage(response, 'assistant');
          this.isTyping = false;
          input.focus();
        }, 800);
      },

      sendQuestion(question) {
        document.getElementById('chatInput').value = question;
        this.sendMessage();
      },

      handleKeyPress(e) {
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          this.sendMessage();
        }
      }
    };
  })();
</script>
