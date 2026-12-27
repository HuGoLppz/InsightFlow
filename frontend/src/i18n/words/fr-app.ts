/** Los textos del resto de la aplicación. Un archivo nuevo de `../fr/` entra solo. */
export default Object.assign({}, ...Object.values(import.meta.glob(
  ['../fr/*.json', '!../fr/{common,landing,auth,help,invitations,report}.json'], { eager: true, import: 'default' },
)))
