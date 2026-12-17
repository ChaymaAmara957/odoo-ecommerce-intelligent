/** @odoo-module ignore **/
/* Widget du chatbot IA : transmet les messages au contrôleur Odoo,
 * qui les relaie au workflow n8n (agent IA Gemini) puis renvoie la réponse. */
(function () {
    "use strict";

    let rpcId = 0;

    function rpc(url, params) {
        return fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "same-origin",
            body: JSON.stringify({ jsonrpc: "2.0", method: "call", id: ++rpcId, params: params || {} }),
        })
            .then((r) => r.json())
            .then((data) => {
                if (data.error) {
                    throw new Error(data.error.message || "Erreur serveur");
                }
                return data.result;
            });
    }

    function escapeHtml(text) {
        const div = document.createElement("div");
        div.textContent = text;
        return div.innerHTML;
    }

    function formatText(text) {
        return escapeHtml(text || "")
            .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
            .replace(/\n/g, "<br/>");
    }

    function init() {
        const root = document.getElementById("ecom_chatbot");
        if (!root || root.dataset.ready) {
            return;
        }
        root.dataset.ready = "1";
        const toggle = root.querySelector(".ecom-chatbot-toggle");
        const panel = root.querySelector(".ecom-chatbot-panel");
        const closeBtn = root.querySelector(".ecom-chatbot-close");
        const list = root.querySelector(".ecom-chatbot-messages");
        const form = root.querySelector(".ecom-chatbot-form");
        const input = root.querySelector(".ecom-chatbot-input");
        let loaded = false;
        let busy = false;

        function addMessage(author, text) {
            const bubble = document.createElement("div");
            bubble.className = "ecom-chatbot-msg ecom-chatbot-msg-" + author;
            bubble.innerHTML = formatText(text);
            list.appendChild(bubble);
            list.scrollTop = list.scrollHeight;
            return bubble;
        }

        function open() {
            panel.classList.remove("d-none");
            toggle.classList.add("d-none");
            input.focus();
            if (!loaded) {
                loaded = true;
                rpc("/ecom_chatbot/history").then((res) => {
                    const messages = (res && res.messages) || [];
                    if (!messages.length) {
                        addMessage("bot", "Bonjour 👋 Je suis l'assistant de " + (root.dataset.shopName || "la boutique") +
                            ". Je peux vérifier la disponibilité d'un produit, suivre votre commande ou enregistrer une demande de retour.");
                    }
                    messages.forEach((m) => addMessage(m.author, m.content));
                }).catch(() => addMessage("bot", "Bonjour 👋 Comment puis-je vous aider ?"));
            }
        }

        function close() {
            panel.classList.add("d-none");
            toggle.classList.remove("d-none");
        }

        toggle.addEventListener("click", open);
        closeBtn.addEventListener("click", close);
        form.addEventListener("submit", (ev) => {
            ev.preventDefault();
            const text = input.value.trim();
            if (!text || busy) {
                return;
            }
            busy = true;
            input.value = "";
            addMessage("user", text);
            const typing = addMessage("bot", "…");
            typing.classList.add("ecom-chatbot-typing");
            rpc("/ecom_chatbot/message", { message: text })
                .then((res) => {
                    typing.remove();
                    addMessage("bot", (res && res.reply) || "Désolé, je n'ai pas compris.");
                    if (res && res.escalate) {
                        addMessage("bot", "Un conseiller a été prévenu et vous recontactera rapidement.");
                    }
                })
                .catch(() => {
                    typing.remove();
                    addMessage("bot", "Désolé, une erreur est survenue. Réessayez dans un instant.");
                })
                .finally(() => {
                    busy = false;
                    input.focus();
                });
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
