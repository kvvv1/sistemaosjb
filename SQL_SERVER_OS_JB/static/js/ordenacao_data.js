
$.fn.dataTable.moment('DD/MM/YYYY'); // Usar o moment.js para formatar e ordenar
$('#orders-table').DataTable({
    "order": [[2, "desc"]],  // A coluna de datas está no índice 2
    "responsive": true,
    "autoWidth": false
});