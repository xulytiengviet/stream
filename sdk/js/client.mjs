const operations = new Set(["discover","github-file","hf-splits","hf-rows","retrieve"]);
export class ViStreamClient {
  constructor(baseUrl, token) {
    this.base = baseUrl.replace(/\/+$/, "");
    this.token = token;
  }
  async call(operation, params, signal) {
    if (!operations.has(operation)) throw new Error("Unsupported operation");
    const response = await this.request(operation,params,signal);
    return response.json();
  }
  async request(operation, params, signal) {
    const r = await fetch(this.base + "/v1/" + operation,{
      method:"POST",headers:{"Content-Type":"application/json","Authorization":"Bearer "+this.token},
      body:JSON.stringify(params),redirect:"error",signal
    });
    if (!r.ok) throw new Error("ViStream HTTP "+r.status);
    return r;
  }
  async *stream(params, signal) {
    const response = await this.request("stream",params,signal);
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    let ended = false;
    try {
      while (true) {
        const {value,done} = await reader.read();
        buf += decoder.decode(value,{stream:!done});
        const lines = buf.split("\n");
        buf = lines.pop();
        for (const line of lines) {
          if (!line.trim()) continue;
          const frame=JSON.parse(line);
          if (frame.type==="end") ended=true;
          if (frame.type==="error") throw new Error(frame.message);
          yield frame;
        }
        if (done) break;
      }
      if (buf.trim() || !ended) throw new Error("Incomplete stream");
    } finally {
      await reader.cancel().catch(()=>{});
      reader.releaseLock();
    }
  }
}
