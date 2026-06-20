export async function getAnalyse(text, lang = "auto") {
    const response = await fetch("/api/getAnalyse", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, lang })
    });

    if (!response.ok) {
        let msg = `HTTP Fehler! Status: ${response.status}`;
        try {
            const errBody = await response.json();
            if (errBody?.detail) msg = errBody.detail;
        } catch (_) {}
        throw new Error(msg);
    }

    return response.json();
}

export async function getAnalyseFile(file, lang = "auto") {
    const formData = new FormData();
    formData.append("file", file);

    const url = `/api/uploadFile?lang=${encodeURIComponent(lang)}`;
    const response = await fetch(url, {
        method: "POST",
        body: formData
    });

    if (!response.ok) {
        let msg = `HTTP Fehler! Status: ${response.status}`;
        try {
            const errBody = await response.json();
            if (errBody?.detail) msg = errBody.detail;
        } catch (_) {}
        throw new Error(msg);
    }

    return response.json();
}
