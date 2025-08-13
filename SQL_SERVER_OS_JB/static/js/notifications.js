// Função para buscar o contador de notificações não lidas
function fetchUnreadNotificationsCount() {
  fetch('/unread_notifications_count', { headers: { 'X-Requested-With': 'XMLHttpRequest' } })
      .then(response => response.json())
      .then(data => {
          const badge = document.getElementById('notification-badge');
          if (badge) {
              if (data.count > 0) {
                  badge.textContent = data.count; // Atualiza o número exibido
                  badge.style.display = 'inline-block'; // Garante que o badge seja exibido
              } else {
                  badge.textContent = '';
                  badge.style.display = 'none'; // Oculta o badge se não houver notificações
              }
          }
      })
      .catch(error => console.error("Erro ao buscar contagem de notificações não lidas:", error));
}

// Função para buscar a lista de notificações
function fetchNotifications() {
  fetch('/notifications', { headers: { 'X-Requested-With': 'XMLHttpRequest' } })
      .then(response => response.text())
      .then(data => {
          const notificationsList = document.getElementById('notifications-list');
          if (notificationsList) {
              notificationsList.innerHTML = data;
          }
      })
      .catch(error => console.error('Erro ao buscar notificações:', error));
}

// Configura intervalos de atualização
fetchUnreadNotificationsCount(); // Atualização inicial
setInterval(fetchUnreadNotificationsCount, 5000); // Atualiza contador a cada 5 segundos
fetchNotifications(); // Atualização inicial
setInterval(fetchNotifications, 10000); // Atualiza notificações a cada 10 segundos

// Configura os botões de marcar como lida
document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('.mark-as-read').forEach(button => {
      button.addEventListener('click', function (event) {
          event.preventDefault();
          const notificationId = this.dataset.notificationId;

          fetch(`/notifications/mark_as_read/${notificationId}`, {
              method: 'GET',
              headers: { 'X-Requested-With': 'XMLHttpRequest' },
          })
              .then(response => response.json())
              .then(data => {
                  if (data.success) {
                      // Atualiza o contador e a lista
                      fetchUnreadNotificationsCount();
                      fetchNotifications();
                  } else {
                      console.error('Erro ao marcar notificação como lida:', data.error);
                  }
              })
              .catch(error => console.error('Erro ao marcar notificação como lida:', error));
      });
  });
});

// Configura o botão de marcar todas como lidas
document.addEventListener('DOMContentLoaded', function () {
  const markAllAsReadButton = document.getElementById('mark-all-as-read');
  if (markAllAsReadButton) {
      markAllAsReadButton.addEventListener('click', function (event) {
          event.preventDefault();

          fetch('/notifications/mark_all_as_read', {
              method: 'GET',
              headers: { 'X-Requested-With': 'XMLHttpRequest' },
          })
              .then(response => {
                  if (response.ok) {
                      // Atualiza a lista e o contador após marcar todas como lidas
                      fetchNotifications();
                      fetchUnreadNotificationsCount();
                  }
              })
              .catch(error => console.error('Erro ao marcar todas as notificações como lidas:', error));
      });
  }
});

// Solicita permissão para exibir notificações do navegador
if (Notification.permission !== 'granted') {
  Notification.requestPermission();
}

// Configura cliques nos botões de "marcar como visto"
document.addEventListener('DOMContentLoaded', function () {
  const markAsViewedButtons = document.querySelectorAll('.mark-as-viewed');
  markAsViewedButtons.forEach(button => {
      button.addEventListener('click', function () {
          if (Notification.permission === 'granted') {
              new Notification('Ordem de Serviço', {
                  body: 'Um setor marcou a OS como vista!',
              });
          }
      });
  });
});
