import { useState } from 'react';
import { Sidebar } from './components/Sidebar';
import { Chat } from './components/Chat';

function App() {
  const [scenario, setScenario] = useState('default_client');

  return (
    <div className="grid grid-cols-1 md:grid-cols-12 h-[100dvh] w-full bg-background overflow-hidden font-sans text-textMain p-4 md:p-8 gap-4 md:gap-8">
      <div className="md:col-span-4 h-full relative z-10">
        <Sidebar scenario={scenario} setScenario={setScenario} />
      </div>
      <div className="md:col-span-8 h-full relative z-0">
        <Chat scenario={scenario} />
      </div>
    </div>
  );
}

export default App;
