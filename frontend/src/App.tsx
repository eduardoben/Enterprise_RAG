import { useState } from 'react';
import { Sidebar } from './components/Sidebar';
import { Chat } from './components/Chat';

function App() {
  const [scenario, setScenario] = useState('default_client');

  return (
    <div className="flex h-screen w-full bg-background overflow-hidden font-sans text-textMain">
      <Sidebar scenario={scenario} setScenario={setScenario} />
      <Chat scenario={scenario} />
    </div>
  );
}

export default App;
