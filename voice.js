// ==========================================
// VOICE ASSISTANT (uses browser speech APIs)
// Works with the existing /api/live, /api/forecast, /api/summary
// ==========================================

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;
let listening = false;
let lastLevel = "normal";


function setVoiceText(text) {
    document.getElementById("voiceText").textContent = text;
}


// Assistant speaks
function speak(text) {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "en-IN";
    window.speechSynthesis.speak(utterance);
}


// Work out the answer from live data
async function answerQuestion(question) {

    const q = question.toLowerCase();

    // Live / forecast questions
    if (/predict|forecast|next hour|expected|will be/.test(q)) {
        const f = await api("/api/forecast");
        if (!f.available) return f.message;
        return "The predicted load for the next hour is " + f.predicted.toFixed(2) + " kilowatts.";
    }

    if (/average/.test(q)) {
        const f = await api("/api/forecast");
        if (!f.available) return f.message;
        return "The recent average load is " + f.average.toFixed(2) + " kilowatts.";
    }

    if (/current|live|load|right now|now/.test(q)) {
        const f = await api("/api/forecast");
        if (!f.available) return f.message;
        return "The current load is " + f.current.toFixed(2) + " kilowatts. " + f.advice;
    }

    // Summary questions
    const s = await api("/api/summary");

    if (/month/.test(q)) {
        return "Your estimated monthly bill is " + s.monthly_bill.toFixed(0) + " rupees.";
    }

    if (/bill|cost|rupee|charge/.test(q)) {
        return "Your estimated daily bill is " + s.daily_bill.toFixed(2) + " rupees.";
    }

    if (/consumption|energy|units|kwh|usage/.test(q)) {
        return "Today's total consumption is " + s.total_energy.toFixed(2) + " kilowatt hours.";
    }

    if (/appliance/.test(q)) {
        return s.active_appliances + " out of " + s.total_appliances + " appliances are currently on.";
    }

    if (/room|highest|most/.test(q)) {
        if (s.rooms.length === 0) return "There are no rooms added yet.";
        const top = s.rooms.reduce((a, b) => (a.energy > b.energy ? a : b));
        return top.name + " uses the most energy, at " + top.energy.toFixed(2) + " kilowatt hours per day.";
    }

    if (/alert|warning|problem/.test(q)) {
        return s.alerts.length === 0 ? "There are no alerts. Everything looks fine." : s.alerts.join(". ");
    }

    if (/advice|recommend|save|tip|suggest/.test(q)) {
        return s.recommendations.length === 0 ? "I have no recommendations right now." : s.recommendations.join(". ");
    }

    return "Sorry, I did not understand. Try asking about the current load, the prediction, the bill, alerts or advice.";
}


// Shared by voice and typed questions
async function handleQuestion(question) {
    setVoiceText('You asked: "' + question + '"\nThinking...');

    try {
        const answer = await answerQuestion(question);
        setVoiceText('You asked: "' + question + '"\n' + answer);
        speak(answer);
    } catch (err) {
        setVoiceText("Could not get live data. Is the Flask server running?");
    }
}


// Typed question
function submitTextQuestion(event) {
    event.preventDefault();

    const input = document.getElementById("textQuestion");
    const question = input.value.trim();
    if (!question) return;

    input.value = "";
    handleQuestion(question);
}


// Mic button
function toggleMic() {

    if (!SpeechRecognition) {
        setVoiceText("Voice input is not supported in this browser. Please use Chrome or Edge.");
        return;
    }

    if (listening) {
        recognition.stop();
        return;
    }

    recognition = new SpeechRecognition();
    recognition.lang = "en-IN";
    recognition.interimResults = false;

    recognition.onstart = function () {
        listening = true;
        document.getElementById("micBtn").classList.add("listening");
        setVoiceText("Listening...");
    };

    recognition.onend = function () {
        listening = false;
        document.getElementById("micBtn").classList.remove("listening");
    };

    recognition.onerror = function (e) {
        setVoiceText("Mic error: " + e.error);
    };

    recognition.onresult = function (e) {
        handleQuestion(e.results[0][0].transcript);
    };

    recognition.start();
}


// Optional: speak automatically when usage turns high
async function checkAutoAlert() {

    if (!document.getElementById("voiceAuto").checked) return;

    try {
        const f = await api("/api/forecast");
        if (f.available && f.level === "high" && lastLevel !== "high") {
            setVoiceText("Alert: " + f.advice);
            speak("Alert. " + f.advice);
        }
        if (f.available) lastLevel = f.level;
    } catch (err) {
        console.error(err);
    }
}

setInterval(checkAutoAlert, 10000);