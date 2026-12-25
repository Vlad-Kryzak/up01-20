// Камера и распознавание работают на устройстве оператора.
const camera = document.querySelector("#camera");
const video = camera.querySelector("video");
const statusLine = camera.querySelector("output");
const canvas = document.createElement("canvas");
const ctx = canvas.getContext("2d", {willReadFrequently: true});
let stream, timer, batch;

function stopCamera() {
    clearTimeout(timer);
    if (stream) stream.getTracks().forEach(track => track.stop());
    stream = null;
    video.srcObject = null;
}

camera.addEventListener("close", stopCamera);
window.addEventListener("pagehide", stopCamera);
document.querySelector("#cancel").onclick = () => camera.close();

document.querySelector("#receive").onclick = async () => {
    batch = null;
    camera.showModal();
    statusLine.textContent = "Наведите камеру на код начала";
    try {
        stream = await navigator.mediaDevices.getUserMedia({
            video: {facingMode: {ideal: "environment"}}, audio: false
        });
        if (!camera.open) return stopCamera();
        video.srcObject = stream;
        await video.play();
        scan();
    } catch {
        stopCamera();
        statusLine.textContent = "Камера недоступна. Проверьте разрешение браузера.";
    }
};

function scan() {
    if (!stream || !camera.open) return;
    if (video.readyState >= 2 && video.videoWidth) {
        const size = Math.min(video.videoWidth, video.videoHeight);
        canvas.width = canvas.height = Math.min(size, 900);
        ctx.drawImage(video, (video.videoWidth - size) / 2, (video.videoHeight - size) / 2,
                      size, size, 0, 0, canvas.width, canvas.height);
        const frame = ctx.getImageData(0, 0, canvas.width, canvas.height);
        const code = jsQR(frame.data, frame.width, frame.height, {inversionAttempts: "dontInvert"});
        if (code) {
            let packet;
            try { packet = JSON.parse(code.data); } catch { packet = null; }
            if (packet && accept(packet)) return;
        }
    }
    timer = setTimeout(scan, 180);
}

// Повтор начала того же цикла не сбрасывает уже прочитанные куски.
function accept(packet) {
    const {id, total, type, number, source, text} = packet;
    if (typeof id !== "string" || !/^[a-f0-9]{32}$/.test(id) ||
        !Number.isSafeInteger(total) || total < 0 || total > 10000) return false;
    if (type === "start" && batch?.id !== id) {
        batch = {id, total, parts: new Map(), next: 1, ended: false};
    }
    if (!batch || batch.id !== id || batch.total !== total) return false;
    if (type === "end") batch.ended = true;
    if (type === "chunk" && Number.isInteger(number) && number >= 1 && number <= total &&
        ["history", "log"].includes(source) && typeof text === "string" && !batch.parts.has(number)) {
        batch.parts.set(number, {number, source, text});
    }
    while (batch.parts.has(batch.next)) batch.next++;
    if (batch.next <= total) {
        statusLine.textContent = "Ждём кусок " + batch.next;
    } else if (!batch.ended) {
        statusLine.textContent = "Ждём конец";
    } else {
        stopCamera();
        saveBatch(batch);
        return true;
    }
    return false;
}

// В локальную программу передаем только готовые строки, без изображений.
async function saveBatch({id, total, parts}) {
    const rows = Array.from(parts.values()).sort((a, b) => a.number - b.number);
    statusLine.textContent = "Сохранение записей…";
    try {
        const response = await fetch("/receive", {
            method: "POST",
            headers: {"Content-Type": "application/json", "X-Token": document.querySelector("[name=token]").value},
            body: JSON.stringify({id, total, rows})
        });
        if (!response.ok) throw new Error();
        location.replace("/");
    } catch {
        statusLine.textContent = "Не удалось сохранить записи. Повторите прием.";
    }
}
