(function () {
  var root = document.documentElement;
  var shareUrl = root.getAttribute("data-share-url");
  var shareTitle = root.getAttribute("data-share-title");
  var toast = document.getElementById("toast");
  var toastTimer;

  function showToast(message) {
    if (!toast) return;
    toast.textContent = message;
    toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toast.hidden = true;
    }, 2000);
  }

  function copyWithFallback() {
    var input = document.createElement("input");
    input.value = shareUrl;
    input.setAttribute("readonly", "");
    input.style.position = "fixed";
    input.style.left = "-9999px";
    document.body.appendChild(input);
    input.select();
    input.setSelectionRange(0, shareUrl.length);
    try {
      document.execCommand("copy");
      showToast("链接已复制");
    } catch (err) {
      showToast("请长按地址栏复制链接");
    }
    document.body.removeChild(input);
  }

  function copyLink() {
    if (!shareUrl) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(shareUrl).then(function () {
        showToast("链接已复制");
      }).catch(copyWithFallback);
      return;
    }
    copyWithFallback();
  }

  function share() {
    if (navigator.share) {
      navigator.share({
        title: shareTitle,
        text: shareTitle,
        url: shareUrl
      }).catch(function (err) {
        if (err && err.name === "AbortError") return;
        copyLink();
      });
      return;
    }
    copyLink();
  }

  var shareBtn = document.querySelector("[data-share]");
  var copyBtn = document.querySelector("[data-copy]");
  if (shareBtn) shareBtn.addEventListener("click", share);
  if (copyBtn) copyBtn.addEventListener("click", copyLink);
})();
