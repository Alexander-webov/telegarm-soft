import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import './index.css'

import Dashboard from './pages/Dashboard'
import Accounts  from './pages/Accounts'
import Channels  from './pages/Channels'
import Campaigns from './pages/Campaigns'
import Offers    from './pages/Offers'
import Analytics from './pages/Analytics'
import Discover  from './pages/Discover'
import { TrackerPage, SettingsPage } from './pages/misc'
import Funnels  from './pages/Funnels'
import ROICalc  from './pages/ROICalc'
import Warmup   from './pages/Warmup'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/"          element={<Dashboard/>}  />
        <Route path="/channels"  element={<Channels/>}   />
        <Route path="/discover"  element={<Discover/>}   />
        <Route path="/campaigns" element={<Campaigns/>}  />
        <Route path="/offers"    element={<Offers/>}     />
        <Route path="/analytics" element={<Analytics/>}  />
        <Route path="/accounts"  element={<Accounts/>}   />
        <Route path="/tracker"   element={<TrackerPage/>}/>
        <Route path="/funnels"   element={<Funnels/>}/>
        <Route path="/roi"      element={<ROICalc/>}/>
        <Route path="/warmup"    element={<Warmup/>}/>
        <Route path="/settings"  element={<SettingsPage/>}/>
      </Routes>
    </BrowserRouter>
    <Toaster
      position="bottom-right"
      toastOptions={{
        style: { background: '#12141a', border: '1px solid #252836', color: '#e8eaf0', fontFamily: 'Syne, sans-serif', fontSize: 13 },
        success: { iconTheme: { primary: '#00ff9d', secondary: '#000' } },
        error:   { iconTheme: { primary: '#ff4757', secondary: '#fff' } },
      }}
    />
  </React.StrictMode>
)
