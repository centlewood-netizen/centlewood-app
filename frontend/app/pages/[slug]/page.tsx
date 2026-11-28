import Link from 'next/link';
import { notFound } from 'next/navigation';
import ContactForm from '../ContactForm';
import { getDictionary } from '../../../lib/i18n';
import { getRequestLocale } from '../../../lib/i18n-server';
import { localePath, type Locale } from '../../../lib/i18n';

type StaticPage = {
  title: string;
  intro: string;
  sections: { title: string; text: string }[];
};

const pages: Record<Locale, Record<string, StaticPage>> = {
  fr: {
    about: {
      title: 'À propos de Centlewood',
      intro: 'Centlewood est une plateforme dédiée à la découverte de films et de séries.',
      sections: [
        { title: 'Découvrez le catalogue', text: 'Parcourez les films, les séries et les bandes-annonces disponibles, puis consultez les informations de chaque contenu.' },
        { title: 'Votre espace personnel', text: 'Connectez-vous pour gérer votre profil, votre liste et retrouver les contenus que vous souhaitez regarder.' },
      ],
    },
    entreprise: {
      title: 'À propos de Centlewood',
      intro: 'Centlewood est une plateforme dédiée à la découverte de films et de séries.',
      sections: [
        { title: 'Découvrez le catalogue', text: 'Parcourez les films, les séries et les bandes-annonces disponibles.' },
        { title: 'Nous contacter', text: 'Notre équipe est à votre écoute pour toute question sur le service.' },
      ],
    },
    contact: {
      title: 'Contactez-nous',
      intro: 'Une question sur Centlewood ? Écrivez-nous et décrivez votre demande afin que nous puissions vous orienter.',
      sections: [
        { title: 'Écrivez-nous directement', text: 'Votre message sera envoyé à notre équipe par e-mail.' },
        { title: 'Pour faciliter la réponse', text: 'Indiquez votre nom, une adresse e-mail valide, l’objet de votre demande et les détails utiles. Ces informations servent à traiter votre message et à vous répondre.' },
      ],
    },
    'audio-subtitles': {
      title: 'Audio et sous-titres',
      intro: 'Les pistes audio et les sous-titres dépendent du contenu et de leur disponibilité.',
      sections: [{ title: 'Options de lecture', text: 'Utilisez les commandes du lecteur lorsqu’une piste audio ou des sous-titres sont proposés pour le contenu.' }],
    },
    'audio_subtitles': {
      title: 'Audio et sous-titres',
      intro: 'Les pistes audio et les sous-titres dépendent du contenu et de leur disponibilité.',
      sections: [{ title: 'Options de lecture', text: 'Utilisez les commandes du lecteur lorsqu’une piste audio ou des sous-titres sont proposés pour le contenu.' }],
    },
    presse: {
      title: 'Presse',
      intro: 'Pour toute demande presse au sujet de Centlewood, contactez notre équipe.',
      sections: [{ title: 'Contact presse', text: 'Utilisez le formulaire de contact en précisant l’objet de votre demande et vos coordonnées professionnelles.' }],
    },
    aide: {
      title: 'FAQ et centre d’aide',
      intro: 'Retrouvez des conseils pour parcourir le catalogue, utiliser la lecture et gérer votre compte.',
      sections: [
        { title: 'Trouver un film', text: 'Ouvrez le catalogue, choisissez un titre et consultez sa fiche pour accéder aux options disponibles.' },
        { title: 'Compte et mot de passe', text: 'Après connexion, ouvrez votre profil pour consulter vos informations ou changer votre mot de passe.' },
        { title: 'Continuer à regarder', text: 'Connectez-vous pour retrouver les contenus commencés et reprendre la lecture lorsqu’une progression est disponible.' },
        { title: 'Problème de lecture', text: 'Vérifiez votre connexion, actualisez la page et essayez un navigateur récent. La lecture dépend aussi de la disponibilité de la vidéo.' },
        { title: 'Commentaires et réactions', text: 'Connectez-vous pour réagir ou commenter les actualités lorsque ces options sont proposées.' },
      ],
    },
    help: {
      title: 'FAQ et centre d’aide',
      intro: 'Retrouvez des conseils pour parcourir le catalogue, utiliser la lecture et gérer votre compte.',
      sections: [
        { title: 'Trouver un film', text: 'Ouvrez le catalogue, choisissez un titre et consultez sa fiche pour accéder aux options disponibles.' },
        { title: 'Compte et mot de passe', text: 'Après connexion, ouvrez votre profil pour consulter vos informations ou changer votre mot de passe.' },
      ],
    },
    confidentialite: {
      title: 'Confidentialité et cookies',
      intro: 'Cette page décrit les informations utilisées par Centlewood pour faire fonctionner le compte, le catalogue et les fonctions de lecture.',
      sections: [
        { title: 'Compte et activité', text: 'Les informations du compte servent à vous connecter et à gérer votre profil. Selon les fonctions utilisées, Centlewood enregistre aussi votre liste, votre progression de lecture, ainsi que vos commentaires et réactions.' },
        { title: 'Stockage sur votre appareil', text: 'Le navigateur conserve les jetons d’authentification dans le stockage de session afin de maintenir votre connexion. Un cookie de préférence peut mémoriser la langue choisie.' },
        { title: 'Messages de contact', text: 'Le formulaire recueille votre nom, votre adresse e-mail, l’objet et le contenu du message pour permettre à l’équipe de traiter votre demande et d’y répondre.' },
        { title: 'Vos choix', text: 'Vous pouvez modifier certaines informations de profil depuis votre compte et changer la langue avec le sélecteur. Pour toute question relative à vos données, utilisez le formulaire de contact.' },
      ],
    },
    conditions: {
      title: 'Conditions d’utilisation',
      intro: 'En utilisant Centlewood, vous acceptez d’utiliser le service de manière légale et respectueuse.',
      sections: [
        { title: 'Compte et sécurité', text: 'Fournissez des informations exactes lors de la création du compte et gardez vos identifiants confidentiels. Vous êtes responsable de l’activité effectuée depuis votre compte.' },
        { title: 'Utilisation du service', text: 'Utilisez Centlewood conformément aux lois applicables et respectez les droits de propriété intellectuelle ainsi que les autres utilisateurs. Les commentaires et réactions ne doivent pas être illicites, menaçants ou abusifs.' },
        { title: 'Catalogue et disponibilité', text: 'Les films, séries, bandes-annonces et fonctionnalités peuvent évoluer ou devenir indisponibles. L’accès à une vidéo dépend de sa disponibilité sur la plateforme.' },
      ],
    },
    terms: {
      title: 'Conditions d’utilisation',
      intro: 'En utilisant Centlewood, vous acceptez d’utiliser le service de manière légale et respectueuse.',
      sections: [
        { title: 'Compte et sécurité', text: 'Fournissez des informations exactes lors de la création du compte et gardez vos identifiants confidentiels. Vous êtes responsable de l’activité effectuée depuis votre compte.' },
        { title: 'Utilisation du service', text: 'Respectez les lois applicables, les droits de propriété intellectuelle et les autres utilisateurs. Les commentaires et réactions ne doivent pas être illicites ou abusifs.' },
        { title: 'Disponibilité', text: 'Les contenus et fonctionnalités proposés peuvent évoluer ou devenir indisponibles.' },
      ],
    },
    'cartes-cadeaux': {
      title: 'Cartes cadeaux',
      intro: 'Consultez les informations affichées sur le site pour connaître la disponibilité des cartes cadeaux.',
      sections: [{ title: 'Disponibilité', text: 'Les options proposées peuvent varier selon le service et la région.' }],
    },
    'gift-cards': {
      title: 'Cartes cadeaux',
      intro: 'Consultez les informations affichées sur le site pour connaître la disponibilité des cartes cadeaux.',
      sections: [{ title: 'Disponibilité', text: 'Les options proposées peuvent varier selon le service et la région.' }],
    },
  },
  en: {
    about: { title: 'About Centlewood', intro: 'Centlewood is a platform for discovering films and series.', sections: [{ title: 'Explore the catalogue', text: 'Browse available films, series and trailers, then open a title to see its information.' }, { title: 'Your personal space', text: 'Sign in to manage your profile and your list.' }] },
    entreprise: { title: 'About Centlewood', intro: 'Centlewood is a platform for discovering films and series.', sections: [{ title: 'Explore the catalogue', text: 'Browse available films, series and trailers.' }] },
    contact: { title: 'Contact us', intro: 'Have a question about Centlewood? Tell us how we can help.', sections: [{ title: 'Write to us', text: 'Your message will be sent to our team by email.' }, { title: 'Help us respond', text: 'Include your name, a valid email address, a subject and the details of your request. We use this information to handle your message and reply.' }] },
    'audio-subtitles': { title: 'Audio and subtitles', intro: 'Audio tracks and subtitles depend on availability for each title.', sections: [{ title: 'Playback options', text: 'Use the player controls when audio tracks or subtitles are available.' }] },
    audio_subtitles: { title: 'Audio and subtitles', intro: 'Audio tracks and subtitles depend on availability for each title.', sections: [{ title: 'Playback options', text: 'Use the player controls when tracks are available.' }] },
    presse: { title: 'Press', intro: 'For press enquiries about Centlewood, contact our team.', sections: [{ title: 'Press contact', text: 'Use the contact form and include your request and professional contact details.' }] },
    aide: { title: 'Help centre and FAQ', intro: 'Find tips for browsing the catalogue, playback and managing your account.', sections: [{ title: 'Find a film', text: 'Browse the catalogue, choose a title and open its page to see the available options.' }, { title: 'Account and password', text: 'Sign in and open your profile to review your details or change your password.' }, { title: 'Continue watching', text: 'Sign in to find started titles and resume playback when progress is available.' }, { title: 'Playback issues', text: 'Check your connection, refresh the page and try a recent browser. Playback also depends on video availability.' }, { title: 'Comments and reactions', text: 'Sign in to react to or comment on news when those options are available.' }] },
    help: { title: 'Help centre and FAQ', intro: 'Find tips for browsing the catalogue, playback and managing your account.', sections: [{ title: 'Find a film', text: 'Browse the catalogue, choose a title and open its page to see the available options.' }, { title: 'Account and password', text: 'Sign in and open your profile to review your details or change your password.' }, { title: 'Continue watching', text: 'Sign in to find started titles and resume playback when progress is available.' }, { title: 'Playback issues', text: 'Check your connection, refresh the page and try a recent browser.' }] },
    confidentialite: { title: 'Privacy and cookies', intro: 'This page explains the information Centlewood uses to operate accounts, the catalogue and playback features.', sections: [{ title: 'Account and activity', text: 'Account information is used to sign you in and manage your profile. Depending on the features you use, Centlewood also stores your list, playback progress, comments and reactions.' }, { title: 'Storage on your device', text: 'Your browser stores authentication tokens in session storage to keep you signed in. A preference cookie may remember your selected language.' }, { title: 'Contact messages', text: 'The contact form collects your name, email address, subject and message so the team can handle your request and reply.' }, { title: 'Your choices', text: 'You can update some profile details in your account and change your language using the selector. For questions about your data, use the contact form.' }] },
    conditions: { title: 'Terms of use', intro: 'By using Centlewood, you agree to use the service lawfully and respectfully.', sections: [{ title: 'Account and security', text: 'Provide accurate information when creating an account and keep your sign-in details confidential. You are responsible for activity carried out through your account.' }, { title: 'Using the service', text: 'Follow applicable laws, respect intellectual property rights and treat other users respectfully. Comments and reactions must not be unlawful, threatening or abusive.' }, { title: 'Catalogue and availability', text: 'Films, series, trailers and features may change or become unavailable. Access to a video depends on its availability on the platform.' }] },
    terms: { title: 'Terms of use', intro: 'By using Centlewood, you agree to use the service lawfully and respectfully.', sections: [{ title: 'Account and security', text: 'Provide accurate information when creating an account and keep your sign-in details confidential. You are responsible for activity carried out through your account.' }, { title: 'Using the service', text: 'Follow applicable laws, respect intellectual property rights and treat other users respectfully.' }, { title: 'Availability', text: 'Content and features may change or become unavailable.' }] },
    'cartes-cadeaux': { title: 'Gift cards', intro: 'Check the information on the site to see whether gift cards are available.', sections: [{ title: 'Availability', text: 'Available options may vary by service and region.' }] },
    'gift-cards': { title: 'Gift cards', intro: 'Check the information on the site to see whether gift cards are available.', sections: [{ title: 'Availability', text: 'Available options may vary by service and region.' }] },
  },
  sw: {
    about: { title: 'Kuhusu Centlewood', intro: 'Centlewood ni jukwaa la kugundua filamu na mifululizo.', sections: [{ title: 'Gundua orodha', text: 'Vinjari filamu, mifululizo na matangazo yanayopatikana.' }, { title: 'Eneo lako', text: 'Ingia ili kudhibiti wasifu na orodha yako.' }] },
    entreprise: { title: 'Kuhusu Centlewood', intro: 'Centlewood ni jukwaa la kugundua filamu na mifululizo.', sections: [{ title: 'Gundua orodha', text: 'Vinjari filamu, mifululizo na matangazo yanayopatikana.' }] },
    contact: { title: 'Wasiliana nasi', intro: 'Una swali kuhusu Centlewood? Tuandikie ili tukusaidie.', sections: [{ title: 'Tuandikie', text: 'Ujumbe wako utatumwa kwa timu yetu kupitia barua pepe.' }, { title: 'Tusaidie kujibu', text: 'Andika jina lako, anwani sahihi ya barua pepe, mada na maelezo ya ombi lako. Taarifa hizi hutumiwa kushughulikia ujumbe wako na kukujibu.' }] },
    'audio-subtitles': { title: 'Sauti na manukuu', intro: 'Sauti na manukuu hutegemea upatikanaji wa kila maudhui.', sections: [{ title: 'Chaguo za kucheza', text: 'Tumia vidhibiti vya kicheza video ikiwa nyimbo zinapatikana.' }] },
    audio_subtitles: { title: 'Sauti na manukuu', intro: 'Sauti na manukuu hutegemea upatikanaji wa kila maudhui.', sections: [{ title: 'Chaguo za kucheza', text: 'Tumia vidhibiti vya kicheza video ikiwa zinapatikana.' }] },
    presse: { title: 'Habari kwa vyombo vya habari', intro: 'Kwa maswali ya vyombo vya habari kuhusu Centlewood, wasiliana na timu yetu.', sections: [{ title: 'Mawasiliano', text: 'Tumia fomu ya mawasiliano na ujumuishe maelezo ya kazi.' }] },
    aide: { title: 'Kituo cha msaada', intro: 'Pata msaada kuhusu katalogi, kucheza video na kusimamia akaunti yako.', sections: [{ title: 'Tafuta filamu', text: 'Vinjari katalogi, chagua jina na ufungue ukurasa wake ili kuona chaguo zilizopo.' }, { title: 'Akaunti na nenosiri', text: 'Ingia na ufungue wasifu wako ili kuangalia taarifa au kubadilisha nenosiri.' }, { title: 'Endelea kutazama', text: 'Ingia ili kuona maudhui uliyoanza na kuendelea pale ulipoishia ikiwa maendeleo yamehifadhiwa.' }, { title: 'Matatizo ya video', text: 'Angalia muunganisho wako, pakia ukurasa upya na ujaribu kivinjari cha kisasa.' }, { title: 'Maoni na hisia', text: 'Ingia ili kutoa maoni au hisia kwenye habari pale chaguo hizo zinapopatikana.' }] },
    help: { title: 'Kituo cha msaada', intro: 'Pata msaada kuhusu katalogi, kucheza video na kusimamia akaunti yako.', sections: [{ title: 'Tafuta filamu', text: 'Vinjari katalogi, chagua jina na ufungue ukurasa wake ili kuona chaguo zilizopo.' }, { title: 'Akaunti na nenosiri', text: 'Ingia na ufungue wasifu wako ili kuangalia taarifa au kubadilisha nenosiri.' }, { title: 'Endelea kutazama', text: 'Ingia ili kuona maudhui uliyoanza na kuendelea pale ulipoishia ikiwa maendeleo yamehifadhiwa.' }, { title: 'Matatizo ya video', text: 'Angalia muunganisho wako, pakia ukurasa upya na ujaribu kivinjari cha kisasa.' }] },
    confidentialite: { title: 'Faragha na vidakuzi', intro: 'Ukurasa huu unaeleza taarifa zinazotumiwa na Centlewood kwa akaunti, katalogi na vipengele vya kucheza video.', sections: [{ title: 'Akaunti na matumizi', text: 'Taarifa za akaunti hutumiwa kukuunganisha na kusimamia wasifu wako. Kulingana na vipengele unavyotumia, Centlewood pia huhifadhi orodha yako, maendeleo ya kutazama, maoni na hisia.' }, { title: 'Hifadhi kwenye kifaa chako', text: 'Kivinjari chako huhifadhi tokeni za uthibitishaji katika hifadhi ya kipindi ili kudumisha muunganisho. Cookie ya mapendeleo inaweza kukumbuka lugha uliyochagua.' }, { title: 'Ujumbe wa mawasiliano', text: 'Fomu ya mawasiliano hukusanya jina lako, barua pepe, mada na ujumbe ili timu iweze kushughulikia ombi lako na kujibu.' }, { title: 'Chaguo zako', text: 'Unaweza kubadilisha baadhi ya taarifa za wasifu kwenye akaunti yako na kubadilisha lugha kwa kutumia kiteuzi. Kwa maswali kuhusu data yako, tumia fomu ya mawasiliano.' }] },
    conditions: { title: 'Masharti ya matumizi', intro: 'Kwa kutumia Centlewood, unakubali kutumia huduma kwa njia halali na yenye heshima.', sections: [{ title: 'Akaunti na usalama', text: 'Toa taarifa sahihi unapofungua akaunti na linda siri za kuingia. Unawajibika kwa shughuli zinazofanywa kupitia akaunti yako.' }, { title: 'Matumizi ya huduma', text: 'Fuata sheria, heshimu haki za uvumbuzi na watumiaji wengine. Maoni na hisia hazipaswi kuwa kinyume cha sheria, za vitisho au za matusi.' }, { title: 'Katalogi na upatikanaji', text: 'Filamu, mifululizo, matangazo na vipengele vinaweza kubadilika au kutopatikana. Ufikiaji wa video hutegemea upatikanaji wake kwenye jukwaa.' }] },
    terms: { title: 'Masharti ya matumizi', intro: 'Kwa kutumia Centlewood, unakubali kutumia huduma kwa njia halali na yenye heshima.', sections: [{ title: 'Akaunti na usalama', text: 'Toa taarifa sahihi unapofungua akaunti na linda siri za kuingia. Unawajibika kwa shughuli zinazofanywa kupitia akaunti yako.' }, { title: 'Matumizi ya huduma', text: 'Fuata sheria, heshimu haki za uvumbuzi na watumiaji wengine.' }, { title: 'Upatikanaji', text: 'Maudhui na vipengele vinaweza kubadilika au kutopatikana.' }] },
    'cartes-cadeaux': { title: 'Kadi za zawadi', intro: 'Angalia tovuti ili kujua kama kadi za zawadi zinapatikana.', sections: [{ title: 'Upatikanaji', text: 'Chaguo zinaweza kutofautiana kulingana na eneo.' }] },
    'gift-cards': { title: 'Kadi za zawadi', intro: 'Angalia tovuti ili kujua kama kadi za zawadi zinapatikana.', sections: [{ title: 'Upatikanaji', text: 'Chaguo zinaweza kutofautiana kulingana na eneo.' }] },
  },
  rn: {
    about: { title: 'Ivyerekeye Centlewood', intro: 'Centlewood ni urubuga rwo kuvumbura amashusho n’ibiganiro.', sections: [{ title: 'Raba ibirimwo', text: 'Rondera amashusho, ibiganiro n’amatangazo aboneka.' }, { title: 'Aho ukoresha', text: 'Injira kugira ucungere umwirondoro n’urutonde rwawe.' }] },
    entreprise: { title: 'Ivyerekeye Centlewood', intro: 'Centlewood ni urubuga rwo kuvumbura amashusho n’ibiganiro.', sections: [{ title: 'Raba ibirimwo', text: 'Rondera amashusho, ibiganiro n’amatangazo aboneka.' }] },
    contact: { title: 'Twandikire', intro: 'Ufise ikibazo kuri Centlewood? Tubwire ico twogufasha.', sections: [{ title: 'Twandikire', text: 'Ubutumwa bwawe burungikwa ku murwi wacu biciye kuri imeyili.' }, { title: 'Kugira turonke ico tugufasha', text: 'Andika izina ryawe, imeyili ikora, umutwe w’ikibazo n’ido n’ido zaco. Aya makuru akoreshwa mu kuraba ubutumwa bwawe no kukwishura.' }] },
    'audio-subtitles': { title: 'Ijwi n’inyandiko z’insobanuro', intro: 'Amajwi n’inyandiko z’insobanuro bivana n’ibiboneka kuri buri kirimwo.', sections: [{ title: 'Ivyerekeye gukina', text: 'Koresha ibikoresho vy’umurisho igihe amajwi canke insobanuro biboneka.' }] },
    audio_subtitles: { title: 'Ijwi n’inyandiko z’insobanuro', intro: 'Amajwi n’inyandiko z’insobanuro bivana n’ibiboneka kuri buri kirimwo.', sections: [{ title: 'Ivyerekeye gukina', text: 'Koresha ibikoresho vy’umurisho igihe biboneka.' }] },
    presse: { title: 'Abamenyeshamakuru', intro: 'Ku bibazo vy’abamenyeshamakuru kuri Centlewood, twandikire.', sections: [{ title: 'Ubutumwa', text: 'Koresha ifomu yo kutwandikira, ushiremwo ico usaba n’aho ukorera.' }] },
    aide: { title: 'Aho gufashirizwa', intro: 'Raba ingene ukoresha katalogi, ukina amavidewo kandi ucungera konti yawe.', sections: [{ title: 'Rondera ishusho', text: 'Rondera muri katalogi, hitamwo ishusho hanyuma ufungure urupapuro rwayo kugira ubone ibiyerekeye.' }, { title: 'Konti n’ijambo ry’ibanga', text: 'Injira, ufungure umwirondoro wawe kugira urabe amakuru canke uhindure ijambo ry’ibanga.' }, { title: 'Bandanya kuraba', text: 'Injira kugira urabe ivyo watanguye no kubandanya aho wari ugeze igihe aho wasomeye habitswe.' }, { title: 'Ingorane z’umurisho', text: 'Suzuma internet, subiramwo gufungura urupapuro kandi ukoreshe umucukumbuzi mushasha.' }, { title: 'Ibitekerezo n’inyiyumvo', text: 'Injira kugira utange igitekerezo canke inyiyumvo ku makuru igihe ubwo buryo buboneka.' }] },
    help: { title: 'Aho gufashirizwa', intro: 'Raba ingene ukoresha katalogi, ukina amavidewo kandi ucungera konti yawe.', sections: [{ title: 'Rondera ishusho', text: 'Rondera muri katalogi, hitamwo ishusho hanyuma ufungure urupapuro rwayo kugira ubone ibiyerekeye.' }, { title: 'Konti n’ijambo ry’ibanga', text: 'Injira, ufungure umwirondoro wawe kugira urabe amakuru canke uhindure ijambo ry’ibanga.' }, { title: 'Bandanya kuraba', text: 'Injira kugira urabe ivyo watanguye no kubandanya aho wari ugeze igihe aho wasomeye habitswe.' }, { title: 'Ingorane z’umurisho', text: 'Suzuma internet, subiramwo gufungura urupapuro kandi ukoreshe umucukumbuzi mushasha.' }] },
    confidentialite: { title: 'Ibanga n’ama cookies', intro: 'Uru rupapuro rusigura amakuru Centlewood ikoresha mu gutanga konti, katalogi n’ibikorwa vyo kuraba amavidewo.', sections: [{ title: 'Konti n’ikoreshwa', text: 'Amakuru ya konti akoreshwa mu kukwinjiza no gucunga umwirondoro wawe. Bivanye n’ibikorwa ukoresha, Centlewood irashobora kandi kubika urutonde rwawe, aho ugeze uraba, ibitekerezo n’inyiyumvo.' }, { title: 'Amakuru abikwa ku gikoresho cawe', text: 'Umucukumbuzi ubika ibimenyetso vy’ukwinjira mu bubiko bw’igihe kugira ugume winjiye. Cookie y’ihitamwo irashobora kwibuka ururimi wahisemwo.' }, { title: 'Ubutumwa bwo kutwandikira', text: 'Ifomu yo kutwandikira ikusanya izina ryawe, imeyili, umutwe n’ubutumwa kugira umurwi ushobore kubusuzuma no kukwishura.' }, { title: 'Amahitamwo yawe', text: 'Urashobora guhindura amakuru amwe amwe y’umwirondoro muri konti yawe no guhindura ururimi. Ku bibazo vyerekeye amakuru yawe, koresha ifomu yo kutwandikira.' }] },
    conditions: { title: 'Amabwirizwa yo gukoresha', intro: 'Ukoresheje Centlewood, wemera gukoresha serivisi mu buryo bwemewe kandi wubaha abandi.', sections: [{ title: 'Konti n’umutekano', text: 'Tanga amakuru y’ukuri igihe ufungura konti kandi ubike neza amakuru yo kwinjira. Ni wewe ujejwe ibikorwa bikorerwa muri konti yawe.' }, { title: 'Gukoresha serivisi', text: 'Kurikiza amategeko, wubahe uburenganzira ku bikorwa n’abandi bakoresha. Ibitekerezo n’inyiyumvo ntibikwiye kuba ibitemewe, ivy’ugutera ubwoba canke ibitutsi.' }, { title: 'Katalogi n’ukuboneka', text: 'Amashusho, ibiganiro, amatangazo n’ibikorwa birashobora guhinduka canke kutaboneka. Kuraba video bivana n’uko iboneka kuri uru rubuga.' }] },
    terms: { title: 'Amabwirizwa yo gukoresha', intro: 'Ukoresheje Centlewood, wemera gukoresha serivisi mu buryo bwemewe kandi wubaha abandi.', sections: [{ title: 'Konti n’umutekano', text: 'Tanga amakuru y’ukuri igihe ufungura konti kandi ubike neza amakuru yo kwinjira. Ni wewe ujejwe ibikorwa bikorerwa muri konti yawe.' }, { title: 'Gukoresha serivisi', text: 'Kurikiza amategeko kandi wubahe uburenganzira ku bikorwa n’abandi bakoresha.' }, { title: 'Ukuboneka', text: 'Ibirimwo n’ibikorwa birashobora guhinduka canke kutaboneka.' }] },
    'cartes-cadeaux': { title: 'Amakarata y’ingabire', intro: 'Raba ku rubuga nimba amakarata y’ingabire aboneka.', sections: [{ title: 'Kuboneka', text: 'Amahitemwo arashobora guhinduka bivanye n’akarere.' }] },
    'gift-cards': { title: 'Amakarata y’ingabire', intro: 'Raba ku rubuga nimba amakarata y’ingabire aboneka.', sections: [{ title: 'Kuboneka', text: 'Amahitemwo arashobora guhinduka bivanye n’akarere.' }] },
  },
};

export default async function StaticPageRoute({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const locale = await getRequestLocale();
  const dictionary = getDictionary(locale);
  const page = pages[locale][slug];
  if (!page) notFound();

  return (
    <main className="screen">
      <article className="catalog-layout static-page">
        <div className="intro">
          <p className="eyebrow">CENTLEWOOD</p>
          <h1>{page.title}</h1>
          <p className="lede">{page.intro}</p>
        </div>
        {slug === 'contact' && <ContactForm />}
        {page.sections.map((section) => (
          <section className="profile-card" key={section.title}>
            <h2>{section.title}</h2>
            <p>{section.text}</p>
          </section>
        ))}
        <nav className="static-page-links" aria-label="Centlewood">
          <Link href={localePath('/films', locale)}>{dictionary.filmsNav}</Link>
          <Link href={localePath('/series', locale)}>{dictionary.seriesNav}</Link>
          <Link href={localePath('/pages/aide', locale)}>{dictionary.helpNav}</Link>
        </nav>
      </article>
    </main>
  );
}
