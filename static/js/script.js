$(document).ready(function() {
    // 初始化Select2
    $('.select2').select2({
        width: '100%',
        theme: 'bootstrap'
    });

    $('.select2-multiple').select2({
        width: '100%',
        theme: 'bootstrap',
        placeholder: "选择电影类型",
        allowClear: true,
        closeOnSelect: false
    });

    // 获取筛选选项
    $.get('/filter_options', function(data) {
        // 填充年份
        data.years.forEach(function(year) {
            $('#year').append(new Option(year, year));
        });

        // 填充语言
        data.languages.forEach(function(lang) {
            $('#language').append(new Option(lang.toUpperCase(), lang));
        });

        // 填充电影类型
        data.genres.forEach(function(genre) {
            $('#genres').append(new Option(genre, genre));
        });

        // 填充制作公司
        data.companies.forEach(function(company) {
            $('#company').append(new Option(company, company));
        });
    });

    // 表单提交
    $('#filter-form').on('submit', function(e) {
        e.preventDefault();
        var btn = $(this).find('button[type="submit"]');
        btn.prop('disabled', true).html('<i class="fas fa-spinner fa-spin me-2"></i>推荐中...');

        $.ajax({
            type: 'POST',
            url: '/recommend',
            data: $(this).serialize(),
            success: function(response) {
                btn.prop('disabled', false).html('<i class="fas fa-search me-2"></i>获取推荐');
                $('html').html(response);
            },
            error: function() {
                btn.prop('disabled', false).html('<i class="fas fa-search me-2"></i>获取推荐');
                alert('获取推荐失败，请重试');
            }
        });
    });
});