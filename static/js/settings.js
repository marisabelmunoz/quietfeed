document.addEventListener('DOMContentLoaded', function () {
  var root = document.documentElement;

  // --- Sliders: update CSS variables + visible output live -------------
  var sliderMap = {
    font_size: { unit: 'px', cssVar: '--font-size' },
    line_height: { unit: '', cssVar: '--line-height' },
    letter_spacing: { unit: 'em', cssVar: '--letter-spacing' },
    max_width: { unit: 'px', cssVar: '--max-width' }
  };

  Object.keys(sliderMap).forEach(function (name) {
    var input = document.querySelector('input[name="' + name + '"]');
    var output = document.getElementById(name + '_out');
    if (!input) return;

    input.addEventListener('input', function () {
      var unit = sliderMap[name].unit;
      if (output) output.textContent = input.value + unit;
      root.style.setProperty(sliderMap[name].cssVar, input.value + unit);
    });
  });

  // --- Theme & font radios: preview instantly ---------------------------
  document.querySelectorAll('input[name="theme"]').forEach(function (radio) {
    radio.addEventListener('change', function () {
      root.setAttribute('data-theme', radio.value);
    });
  });

  document.querySelectorAll('input[name="font_family"]').forEach(function (radio) {
    radio.addEventListener('change', function () {
      root.setAttribute('data-font', radio.value);
    });
  });

  // --- Underline links & reduce motion: preview instantly ---------------
  var underline = document.querySelector('input[name="underline_links"]');
  if (underline) {
    underline.addEventListener('change', function () {
      root.setAttribute('data-underline', underline.checked ? 'true' : 'false');
    });
  }

  var reduceMotion = document.querySelector('input[name="reduce_motion"]');
  if (reduceMotion) {
    reduceMotion.addEventListener('change', function () {
      root.setAttribute('data-motion', reduceMotion.checked ? 'reduce' : 'normal');
    });
  }
});
