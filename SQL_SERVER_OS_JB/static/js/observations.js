/**
 * Arquivo para gerenciar as operações AJAX das observações
 */

// Função para configurar os modais de observação
function setupObservationModals() {
    // 1. Edição de Observações (AJAX + Modal)
    $('#editObservationModal').on('show.bs.modal', function (event) {
        var button = $(event.relatedTarget);
        var obsId = button.data('id');
        var obsText = button.data('text');
        $('#edit-obs-id').val(obsId);
        $('#edit-obs-text').val(obsText);
        
        // Atualizar o contador de caracteres ao abrir o modal
        updateCharacterCount('#edit-obs-text', '#edit-char-count');
    });
    
    // Adicionar contador de caracteres em todos os textareas
    setupCharacterCounter('#edit-obs-text', '#edit-char-count');
    setupCharacterCounter('#observation', '#observation-char-count');
    setupCharacterCounter('#cancellation_reason', '#cancellation-char-count');
    setupCharacterCounter('#resend_reason', '#resend-char-count');

    $('#editObservationForm').submit(function (e) {
        e.preventDefault();
        
        var obsId = $('#edit-obs-id').val();
        var obsText = $('#edit-obs-text').val();
        
        // Adicionar token CSRF se necessário
        var csrfToken = $('meta[name="csrf-token"]').attr('content');
        var data = { 
            obs_id: obsId, 
            observation: obsText 
        };
        
        // Se houver token CSRF, adicione-o
        if (csrfToken) {
            data['csrf_token'] = csrfToken;
        }
        
        $.ajax({
            url: "/edit_observation_ajax",
            type: "POST",
            data: data,
            success: function (response) {
                if (response.success) {
                    $('#obs-text-' + obsId).text(obsText);
                    $('#editObservationModal').modal('hide');
                    // Exibir mensagem de sucesso
                    showAlert("Observação atualizada com sucesso!", "success");
                } else {
                    showAlert(response.message || "Erro ao editar observação.", "danger");
                }
            },
            error: function (xhr, status, error) {
                console.error("Erro AJAX:", error);
                showAlert("Erro ao editar observação. Verifique o console para mais detalhes.", "danger");
            }
        });
    });
}

// Função para excluir uma observação
function deleteObservation(obsId) {
    if (confirm("Tem certeza que deseja excluir esta observação?")) {
        // Adicionar token CSRF se necessário
        var csrfToken = $('meta[name="csrf-token"]').attr('content');
        var data = { 
            obs_id: obsId 
        };
        
        // Se houver token CSRF, adicione-o
        if (csrfToken) {
            data['csrf_token'] = csrfToken;
        }
        
        $.ajax({
            url: "/delete_observation_ajax",
            type: "POST",
            data: data,
            success: function (response) {
                if (response.success) {
                    $('#observation-' + obsId).fadeOut(300, function() {
                        $(this).remove();
                    });
                    // Exibir mensagem de sucesso
                    showAlert("Observação excluída com sucesso!", "success");
                } else {
                    showAlert(response.message || "Erro ao excluir observação.", "danger");
                }
            },
            error: function (xhr, status, error) {
                console.error("Erro AJAX:", error);
                showAlert("Erro ao excluir observação. Verifique o console para mais detalhes.", "danger");
            }
        });
    }
}

// Função auxiliar para exibir alertas
function showAlert(message, type) {
    var alertDiv = $('<div class="alert alert-' + type + ' alert-dismissible fade show" role="alert">' +
                    message +
                    '<button type="button" class="close" data-dismiss="alert" aria-label="Close">' +
                    '<span aria-hidden="true">&times;</span>' +
                    '</button>' +
                    '</div>');
    
    $('#alertContainer').append(alertDiv);
    
    // Auto-remover após 5 segundos
    setTimeout(function() {
        alertDiv.alert('close');
    }, 5000);
}

// Inicializar quando o documento estiver pronto
$(document).ready(function() {
    setupObservationModals();
    
    // Expor a função deleteObservation globalmente
    window.deleteObservation = deleteObservation;
});

// Função para configurar contador de caracteres em campos de texto
function setupCharacterCounter(textareaSelector, counterId) {
    // Adicionar elemento contador após o textarea se ainda não existir
    if ($(counterId).length === 0) {
        $(textareaSelector).after('<small id="' + counterId.substring(1) + '" class="form-text text-muted text-right">0/1000 caracteres</small>');
    }
    
    // Atualizar contador quando o usuário digitar
    $(textareaSelector).on('input', function() {
        updateCharacterCount(textareaSelector, counterId);
    });
}

// Função para atualizar o contador de caracteres
function updateCharacterCount(textareaSelector, counterId) {
    var maxLength = $(textareaSelector).attr('maxlength') || 1000;
    var currentLength = $(textareaSelector).val().length;
    $(counterId).text(currentLength + '/' + maxLength + ' caracteres');
    
    // Adicionar classe de alerta quando chegar perto do limite
    if (currentLength >= maxLength * 0.9) {
        $(counterId).removeClass('text-muted').addClass('text-danger');
    } else {
        $(counterId).removeClass('text-danger').addClass('text-muted');
    }
}
