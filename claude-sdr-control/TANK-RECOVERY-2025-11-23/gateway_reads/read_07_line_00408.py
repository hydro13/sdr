   825→            self.streaming_task = asyncio.create_task(self.continuous_capture_loop())
   826→            logger.info(f"[STREAMING] Stream restarted at {frequency/1e6:.3f} MHz")
   827→
   828→        # Notify all subscribers of frequency change
   829→        for subscriber in self.streaming_subscribers:
   830→            try:
   831→                await subscriber['websocket'].send(json.dumps({
   832→                    'type': 'frequency_changed',
   833→                    'frequency': frequency
   834→                }))
   835→            except Exception as e:
   836→                logger.error(f"[STREAMING] Error notifying subscriber: {e}")
   837→
   838→        await websocket.send(json.dumps({
   839→            'type': 'status',
   840→            'status': 'ok',
   841→            'message': f'Frequency changed to {frequency/1e6:.3f} MHz',
   842→            'frequency': frequency
   843→        }))
   844→
   845→    async def handle_stop(self, websocket, client_id):
   846→        """
   847→        Handle stop command (backward compatible)
   848→
   849→        Args:

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
