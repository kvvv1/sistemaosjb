// Modificações nos scripts de modal para observações
document.addEventListener("DOMContentLoaded", function () {
    // Configurações para os modais de observações
    setupObservationModals();
    
    // 3. Atualiza ação dos modais dinâmicos
    $('#cancelOSModal').on('show.bs.modal', function (event) {
        var osId = $(event.relatedTarget).data('os-id');
        $('#cancelOSForm').attr('action', '/cancel/' + osId);
    });

    $('#deleteOSModal').on('show.bs.modal', function (event) {
        var osId = $(event.relatedTarget).data('os-id');
        $('#deleteOSForm').attr('action', '/delete/' + osId);
    });

    $('#returnModal').on('show.bs.modal', function (event) {
        var sectorId = $(event.relatedTarget).data('sector-id');
        $('#returnForm').attr('action', '/return/' + sectorId);
        $('#sectorInput').val(sectorId);
    });

    // Script para alternar as versões de colapsos e permitir fechamento manual
    $(document).on('click', '.version-toggle', function (e) {
        var target = $(this).attr('href');
        $(target).collapse('toggle');
        e.preventDefault();
    });

    $('.collapse').on('show.bs.collapse', function () {
        $('.collapse').not(this).collapse('hide');
    });

    // Script para fechar o colapso ao clicar no botão de fechamento
    $(document).on('click', '.close-version', function (e) {
        var target = $(this).data('target');
        $(target).collapse('hide');
    });

    // Previne o envio automático do formulário de reenvio
    $('#resendForm').on('submit', function (event) {
        if ($('#resend_reason').val().trim() === '') {
            event.preventDefault();
            alert('Por favor, preencha o motivo do reenvio.');
        }
    });
});
