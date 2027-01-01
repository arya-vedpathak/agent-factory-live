import React from 'react'
import ReactDOM from 'react-dom/client'
import Factory from './Factory.jsx'
import TeamGate from './Team.jsx'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <TeamGate>{({ user, logout }) => <Factory user={user} logout={logout} />}</TeamGate>
  </React.StrictMode>
)
