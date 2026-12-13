(() => {
    const photoWidget = document.querySelector("[data-edit-photo-preview]");

    if (photoWidget) {
        const fileInput = photoWidget.querySelector('input[type="file"]');
        const panel = photoWidget.querySelector("[data-new-photo-panel]");
        const preview = photoWidget.querySelector("[data-new-photo-image]");
        let previewUrl = null;

        fileInput.addEventListener("change", () => {
            if (previewUrl) {
                URL.revokeObjectURL(previewUrl);
                previewUrl = null;
            }

            const file = fileInput.files[0];
            if (!file) {
                preview.removeAttribute("src");
                panel.hidden = true;
                return;
            }

            previewUrl = URL.createObjectURL(file);
            preview.src = previewUrl;
            panel.hidden = false;
        });
    }
})();
