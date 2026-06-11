import asyncio
from pymodbus.client import AsyncModbusTcpClient

class AeronauticaPLCControl:
    def __init__(self, host="192.168.1.1"):
        self.host = host
        self.port = 502
        self.client = None
        self.slave_id = 1
        
        # --- ENDEREÇOS BASE 0 ---
        self.ADDR_COMANDO = 0  # Coil 0
        self.ADDR_RETORNO = 1  # Coil 1
        
        # Controle de Fluxo
        self.ciclo_em_curso = False
        self.monitoramento_ativo = True

    async def conectar(self):
        self.client = AsyncModbusTcpClient(self.host, port=self.port)
        return await self.client.connect()

    async def escrever_coil(self, addr, estado: bool):
        if self.client and self.client.connected:
            await self.client.write_coil(addr, estado, slave=self.slave_id)

    async def ler_retorno(self) -> bool:
        if self.client and self.client.connected:
            result = await self.client.read_coils(self.ADDR_RETORNO, count=1, slave=self.slave_id)
            if not result.isError():
                return result.bits[0]
        return False

    async def loop_monitoramento(self):
        """
        Este loop roda sempre, mas a lógica de reset só 
        funciona quando self.ciclo_em_curso for True.
        """
        while self.monitoramento_ativo:
            if self.client and self.client.connected:
                try:
                    # Só verificamos a Coil 1 se o usuário deu 'on'
                    if self.ciclo_em_curso:
                        status_finito = await self.ler_retorno()
                        
                        if status_finito:
                            print(f"\n✅ [CICLO FINALIZADO] CLP ativou Coil {self.ADDR_RETORNO}.")
                            
                            # Ação de desligamento (Ação 2 do seu fluxo)
                            await self.escrever_coil(self.ADDR_COMANDO, False)
                            print(f"🛑 [AUTO] Coil {self.ADDR_COMANDO} desligada com sucesso.")
                            
                            # Finaliza o ciclo e volta para o estado de espera (IDLE)
                            self.ciclo_em_curso = False
                            print("💤 Aguardando novo comando 'on' no terminal...")
                
                except Exception as e:
                    print(f"⚠️ Erro na leitura de monitoramento: {e}")
            
            await asyncio.sleep(0.1) # Polling de 100ms

    async def terminal_interativo(self):
        print("\n" + "="*50)
        print("      🚀 SISTEMA AERONÁUTICA - CICLO ÚNICO")
        print("="*50)
        print(" COMANDOS:")
        print("  on  : Disparar um ciclo único")
        print("  off : Forçar reset (emergência)")
        print("  q   : Sair")
        print("-" * 50)

        loop = asyncio.get_event_loop()
        while True:
            # Captura o comando do teclado sem travar o loop de monitoramento
            cmd = await loop.run_in_executor(None, input, ">> ")
            cmd = cmd.strip().lower()

            if cmd == "on":
                if not self.ciclo_em_curso:
                    print("🚀 Enviando comando de início (Coil 0 = ON)...")
                    await self.escrever_coil(self.ADDR_COMANDO, True)
                    self.ciclo_em_curso = True # Habilita o monitor para este ciclo
                else:
                    print("⚠️ Ciclo já está rodando! Aguarde o reset automático.")
            
            elif cmd == "off":
                print("🛑 Reset forçado pelo usuário.")
                await self.escrever_coil(self.ADDR_COMANDO, False)
                self.ciclo_em_curso = False

            elif cmd == "q":
                self.monitoramento_ativo = False
                print("Desligando...")
                break

async def main():
    app = AeronauticaPLCControl(host="192.168.1.1")
    
    if await app.conectar():
        print("✅ Conectado ao CLP.")
        # Garante que começa com o comando em OFF
        await app.escrever_coil(app.ADDR_COMANDO, False)
        
        # Roda o monitoramento e o terminal em paralelo
        await asyncio.gather(
            app.loop_monitoramento(),
            app.terminal_interativo()
        )
    else:
        print("❌ Erro de conexão com o CLP.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass