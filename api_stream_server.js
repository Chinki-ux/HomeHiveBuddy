const express = require('express');
const cors = require('cors');
const app = express();
app.use(cors());

let clients = [];
function sendEvent(data) {
    const payload = `data: ${JSON.stringify(data)}\n\n`;
    clients.forEach(res => res.write(payload));
}

// SSE endpoint
app.get('/api/stream', (req, res) => {
    res.set({
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive'
    });
    res.flushHeaders();
    res.write('retry: 3000\n\n');
    clients.push(res);

    req.on('close', () => {
        clients = clients.filter(c => c !== res);
    });
});

// Example: Simulate new poll/event/ticket/status updates
setInterval(() => {
    // Replace with real DB triggers or bot hooks
    // New poll
    sendEvent({type: 'new_poll', poll: {
        id: 'POLL' + Math.floor(Math.random()*10000),
        question: 'Realtime poll ' + Date.now(),
        options: ['Yes', 'No'],
        createdBy: 'admin',
        creatorName: 'Admin',
        createdAt: new Date(),
        status: 'active',
        votes: {'Yes': [], 'No': []},
        totalVotes: 0
    }});
    // New event
    sendEvent({type: 'new_event', event: {
        id: 'EVT' + Math.floor(Math.random()*10000),
        name: 'Realtime event ' + Date.now(),
        dateTime: new Date(),
        location: 'Main Hall',
        description: 'Realtime event created',
        status: 'planned',
        attendees: 0,
        maxAttendees: 50
    }});
    // New ticket
    sendEvent({type: 'new_ticket', ticket: {
        id: 'T' + Math.floor(Math.random()*10000),
        userId: 123456,
        username: 'admin',
        description: 'Realtime ticket ' + Date.now(),
        location: 'Room 101',
        priority: 'P2',
        status: 'Open',
        createdAt: new Date(),
        isVoiceRequest: false
    }});
    // Status update
    sendEvent({type: 'status_update', status: {
        entity: 'ticket',
        id: 'T1001',
        status: 'Resolved'
    }});
}, 15000); // Every 15 seconds for demo

app.listen(3001, () => console.log('SSE server running on port 3001'));
