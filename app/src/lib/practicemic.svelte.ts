// The microphone of a practice screen: opened when the person presses Start, closed when they stop or leave the screen.
import { openMic, type Mic } from './capture';
import { explainError } from './errors';
import { listMics, rememberMic, savedMic, type MicInfo } from './micpref';

export class PracticeMic {
  mic: Mic | null = null;
  label = $state('');
  id = $state<string | undefined>();
  mics = $state<MicInfo[]>([]);
  error = $state('');

  async open(id: string | undefined = this.id ?? savedMic()): Promise<Mic | null> {
    this.error = '';
    try {
      this.close();
      this.mic = await openMic(id, () => rememberMic(undefined));
      this.label = this.mic.label;
      this.id = this.mic.settings.deviceId;
      await this.refresh();
      return this.mic;
    } catch (e) {
      this.error = explainError(e);
      return null;
    }
  }
  async refresh() {
    try {
      this.mics = await listMics();
    } catch {
      this.mics = [];
    }
  }
  close() {
    this.mic?.close();
    this.mic = null;
  }
}
