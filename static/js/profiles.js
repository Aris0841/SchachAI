import {$, api, el, button, dialog, notify, confirmAction} from './ui.js';
import {momoProfile, avatar} from './momo.js';

function edit(profile) {
  const name = el('input');
  name.placeholder = 'Name aus White oder Black';
  name.maxLength = 80;
  name.value = profile?.name || '';
  name.required = true;
  const form = el('form');
  form.append(name,el('button','Speichern','primary'));
  form.onsubmit = async event => {
    event.preventDefault();
    form.lastChild.disabled = true;
    try {
      await api(profile ? 'profiles/'+profile.id : 'profiles',{name:name.value},profile?'PATCH':'POST');
      await profiles();
    } catch (error) { notify(error.message); }
    finally { form.lastChild.disabled = false; }
  };
  dialog(profile?'Profil umbenennen':'Profil anlegen',el('p','Der Name muss dem Spielernamen in den PGN-Kopfdaten entsprechen.'),form);
  name.focus();
}

function details(profile) {
  const path = 'profiles/' + profile.id;
  const file = el('input');
  file.type = 'file';
  file.accept = '.pgn';
  const upload = button('PGN importieren',async () => {
    if (!file.files.length) return notify('Bitte eine Datei auswählen.');
    const form = new FormData();
    form.append('file',file.files[0]);
    upload.disabled = true;
    try {
      const result = await api(path+'/import',form);
      await profiles('Importierte Partien – ' + result.imported + ' · Duplikate – ' +
        result.duplicates + ' · Trainingsbeispiele – ' + result.examples);
    } catch (error) { notify(error.message); }
    finally { upload.disabled = false; }
  },'primary');
  dialog(profile.name,el('p','Wähle eine UTF-8-Datei mit einer oder mehreren Partien von „'+profile.name+'“ (bis 2 MiB inklusive Upload-Daten).'),
    file,upload,button('Umbenennen',()=>edit(profile)),button('Profil löschen',()=>
      confirmAction('Profil löschen','Auch alle zugehörigen Importe und Trainingsbeispiele werden gelöscht.',async()=>{
        try { await api(path,null,'DELETE'); await profiles(); } catch(error) { notify(error.message); }
      })),button('Zurück',()=>profiles()));
}

async function profiles(message) {
  try {
    const list = await api('profiles');
    const entries = list.map(profile => button(profile.name + ' · ' + profile.games + ' Partien',()=>details(profile),'entry'));
    const momoEntry = button('Momo · Profil & Einstellungen',momoProfile,'profile-link');
    const image = new Image();
    image.src = avatar;
    image.alt = '';
    momoEntry.prepend(image);
    dialog('Spielerprofile',momoEntry,el('p',message || 'Weitere Profile für das PGN-Archiv. Momos Training erfolgt separat.'),
      ...entries,button('Profil anlegen',()=>edit(),'primary'));
  } catch (error) { notify(error.message); }
}
$('profiles').onclick = () => profiles();
