// A user edit takes precedence over later automatic suggestions.
(function () {
    var file = document.querySelector('input[name="file"]');
    var name = document.querySelector('input[name="name"]');
    var suggestion = '';
    var edited = false;
    name.addEventListener('input', function () {
        edited = name.value !== '';
    });
    file.addEventListener('change', function () {
        if (!file.files.length || edited || (name.value && name.value !== suggestion)) return;
        var filename = file.files[0].name;
        var dot = filename.lastIndexOf('.');
        suggestion = dot > 0 ? filename.slice(0, dot) : filename;
        name.value = suggestion;
    });
}());
