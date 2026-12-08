"""Official Brawlhalla Crossovers, Battle Pass Final/Progression Skins, and Mythic/Epic Shop Skins (unlocked at Legend Lv. 50)."""

from dataclasses import dataclass
from typing import Optional

from .legends import legend_portrait_url, normalize_legend

SKIN_UNLOCK_LEGEND_LEVEL = 50


@dataclass(frozen=True)
class SkinInfo:
    skin_id: str
    name: str
    legend_name: str
    category: str  # 'metadev' | 'crossover' | 'battle_pass' | 'mythic'
    origin: str
    price: int
    portrait_file: str
    required_legend_level: int = SKIN_UNLOCK_LEGEND_LEVEL

    @property
    def portrait_url(self) -> str:
        return f"/assets/skins/{self.portrait_file}"


SKINS_CATALOG: list[SkinInfo] = [
    # All 12 Official Brawlhalla Metadev Skins (BCX 2015–2026)
    SkinInfo('metadev_orion', 'Metadev Orion', 'Orion', 'metadev', 'Metadev • BCX 2015', 28000, 'metadev_orion.svg'),
    SkinInfo('metadev_brynn', 'Metadev Brynn', 'Brynn', 'metadev', 'Metadev • BCX 2016', 28000, 'metadev_brynn.svg'),
    SkinInfo('metadev_ember', 'Metadev Ember', 'Ember', 'metadev', 'Metadev • BCX 2017', 28000, 'metadev_ember.svg'),
    SkinInfo('metadev_bodvar', 'Metadev Bödvar', 'Bödvar', 'metadev', 'Metadev • BCX 2018', 28000, 'metadev_bodvar.svg'),
    SkinInfo('metadev_asuri', 'Metadev Asuri', 'Asuri', 'metadev', 'Metadev • BCX 2019', 28000, 'metadev_asuri.svg'),
    SkinInfo('metadev_fait', 'Metadev Fait', 'Fait', 'metadev', 'Metadev • BCX 2020', 28000, 'metadev_fait.svg'),
    SkinInfo('metadev_barraza', 'Metadev Barraza', 'Barraza', 'metadev', 'Metadev • BCX 2021', 28000, 'metadev_barraza.svg'),
    SkinInfo('metadev_teros', 'Metadev Teros', 'Teros', 'metadev', 'Metadev • BCX 2022', 28000, 'metadev_teros.svg'),
    SkinInfo('metadev_val', 'Metadev Val', 'Val', 'metadev', 'Metadev • BCX 2023', 28000, 'metadev_val.svg'),
    SkinInfo('metadev_nix', 'Metadev Nix', 'Nix', 'metadev', 'Metadev • BCX 2024', 28000, 'metadev_nix.svg'),
    SkinInfo('metadev_jaeyun', 'Metadev Jaeyun', 'Jaeyun', 'metadev', 'Metadev • BCX 2025', 28000, 'metadev_jaeyun.svg'),
    SkinInfo('metadev_kor', 'Metadev Kor', 'Kor', 'metadev', 'Metadev • BCX 2026', 28000, 'metadev_kor.svg'),
    SkinInfo('ascended_wushang', 'Ascended Wu Shang', 'Wu Shang', 'mythic', 'Mítica Ascended (Loja)', 32000, 'ascended_wushang.svg'),
    SkinInfo('ascended_mordex', 'Ascended Mordex', 'Mordex', 'mythic', 'Mítica Ascended (Loja)', 35000, 'ascended_mordex.svg'),
    SkinInfo('ascended_nix', 'Ascended Nix', 'Nix', 'mythic', 'Mítica Ascended (Loja)', 34000, 'ascended_nix.svg'),
    SkinInfo('ascended_teros', 'Ascended Teros', 'Teros', 'mythic', 'Mítica Ascended (Loja)', 32000, 'ascended_teros.svg'),
    SkinInfo('void_zenith_artemis', 'Void Zenith Artemis', 'Artemis', 'mythic', 'Épica Lendária (Loja)', 24000, 'void_zenith_artemis.svg'),
    SkinInfo('akuma_shinobi_priya', 'Akuma Shinobi Priya', 'Priya', 'mythic', 'Épica Lendária (Loja)', 24000, 'akuma_shinobi_priya.svg'),
    SkinInfo('super_metal_rayman', 'Super Metal Rayman', 'Rayman', 'mythic', 'Épica Lendária (Loja)', 22000, 'super_metal_rayman.svg'),
    SkinInfo('inari_yumiko', 'Inari Yumiko', 'Yumiko', 'mythic', 'Épica Lendária (Loja)', 23000, 'inari_yumiko.svg'),
    SkinInfo('vampire_huntress_cassidy', 'Vampire Huntress Cassidy', 'Cassidy', 'mythic', 'Épica Lendária (Loja)', 22000, 'vampire_huntress_cassidy.svg'),
    SkinInfo('ragnir_king_darkness', 'Ragnir, King of Darkness', 'Ragnir', 'mythic', 'Épica Lendária (Loja)', 23000, 'ragnir_king_darkness.svg'),
    SkinInfo('infernal_warlock_volkov', 'Infernal Warlock Volkov', 'Volkov', 'mythic', 'Épica Lendária (Loja)', 23000, 'infernal_warlock_volkov.svg'),
    SkinInfo('zariel_exalted', 'Zariel the Exalted', 'Zariel', 'mythic', 'Épica Lendária (Loja)', 22000, 'zariel_exalted.svg'),
    SkinInfo('fell_empress_nai', 'Fell Empress Nai', 'Queen Nai', 'mythic', 'Épica Lendária (Loja)', 22000, 'fell_empress_nai.svg'),
    SkinInfo('raptor_betrayer', 'Raptor, the Betrayer', 'Red Raptor', 'mythic', 'Épica Lendária (Loja)', 23000, 'raptor_betrayer.svg'),
    SkinInfo('akuma_no_kogo_hattori', 'Akuma no Kogo Hattori', 'Hattori', 'battle_pass', 'Passe de Batalha 1 (Final)', 15000, 'akuma_no_kogo_hattori.svg'),
    SkinInfo('obake_petra', 'Obake Petra (Tier 3)', 'Petra', 'battle_pass', 'Passe de Batalha 1 (Progressão)', 13500, 'obake_petra.svg'),
    SkinInfo('retro_reaper_nix', 'Retro Reaper Nix', 'Nix', 'battle_pass', 'Passe de Batalha 2 (Final)', 15000, 'retro_reaper_nix.svg'),
    SkinInfo('future_wave_val', 'Future Wave Val (Tier 3)', 'Val', 'battle_pass', 'Passe de Batalha 2 (Progressão)', 13500, 'future_wave_val.svg'),
    SkinInfo('aurora_brynn', 'Aurora Brynn', 'Brynn', 'battle_pass', 'Passe de Batalha 3 (Final)', 15000, 'aurora_brynn.svg'),
    SkinInfo('jormungandr_mako', 'Jörmungandr Mako (Tier 3)', 'Mako', 'battle_pass', 'Passe de Batalha 3 (Progressão)', 13500, 'jormungandr_mako.svg'),
    SkinInfo('soulbound_diana', 'Soulbound Diana', 'Diana', 'battle_pass', 'Passe de Batalha 4 (Final)', 15000, 'soulbound_diana.svg'),
    SkinInfo('octavius_mordex', 'Octavius Mordex (Tier 3)', 'Mordex', 'battle_pass', 'Passe de Batalha 4 (Progressão)', 15500, 'octavius_mordex.svg'),
    SkinInfo('orion_prime', 'Orion Prime', 'Orion', 'battle_pass', 'Passe de Batalha 5 (Final)', 15000, 'orion_prime.svg'),
    SkinInfo('event_horizon_artemis', 'Event Horizon Artemis (Tier 3)', 'Artemis', 'battle_pass', 'Passe de Batalha 5 (Progressão)', 14500, 'event_horizon_artemis.svg'),
    SkinInfo('fangwild_heart_ember', "Fangwild's Heart Ember", 'Ember', 'battle_pass', 'Passe de Batalha 6 (Final)', 15000, 'fangwild_heart_ember.svg'),
    SkinInfo('elder_wild_ragnir', 'Elder Wild Ragnir (Tier 3)', 'Ragnir', 'battle_pass', 'Passe de Batalha 6 (Progressão)', 13500, 'elder_wild_ragnir.svg'),
    SkinInfo('wu_shang_seeker', 'Wu Shang, the Seeker (Tier 3)', 'Wu Shang', 'battle_pass', 'Passe de Batalha 7 (Progressão)', 14000, 'wu_shang_seeker.svg'),
    SkinInfo('luminous_paladin_jaeyun', 'Luminous Paladin Jaeyun (Tier 3)', 'Jaeyun', 'battle_pass', 'Passe de Batalha 7 (Final)', 15000, 'luminous_paladin_jaeyun.svg'),
    SkinInfo('termidex_mordex', 'Termidex', 'Mordex', 'battle_pass', 'Passe de Batalha 8 (Final)', 15500, 'termidex_mordex.svg'),
    SkinInfo('corrupted_blood_tezca', 'Corrupted Blood Tezca (Tier 3)', 'Tezca', 'battle_pass', 'Passe de Batalha 8 (Progressão)', 14000, 'corrupted_blood_tezca.svg'),
    SkinInfo('ashen_warmonger_roland', 'Ashen Warmonger Roland', 'Sir Roland', 'battle_pass', 'Passe de Batalha 9 (Final)', 15000, 'ashen_warmonger_roland.svg'),
    SkinInfo('fallen_prince_teros', 'Fallen Prince Teros (Tier 3)', 'Teros', 'battle_pass', 'Passe de Batalha 10 (Progressão)', 14500, 'fallen_prince_teros.svg'),
    SkinInfo('ascendant_azoth', 'Ascendant Azoth (Tier 3)', 'Azoth', 'battle_pass', 'Passe de Batalha 11 (Progressão)', 14000, 'ascendant_azoth.svg'),
    SkinInfo('shinobi_jiro', 'Shinobi no Mono Jiro (Tier 3)', 'Jiro', 'battle_pass', 'Passe de Batalha 12 (Progressão)', 14500, 'shinobi_jiro.svg'),
    SkinInfo('imugi_millennium_dragon', 'Imugi, Millennium Dragon (Tier 3)', 'Imugi', 'battle_pass', 'Passe de Batalha 13 (Progressão)', 15000, 'imugi_millennium_dragon.svg'),
    SkinInfo('magyar_apostate', 'Magyar the Apostate (Tier 3)', 'Magyar', 'battle_pass', 'Passe de Batalha 14 (Progressão)', 15000, 'magyar_apostate.svg'),
    SkinInfo('chun_li', 'Chun-Li', 'Wu Shang', 'crossover', 'Street Fighter', 18000, 'chun_li.svg'),
    SkinInfo('ryu', 'Ryu', 'Petra', 'crossover', 'Street Fighter', 18000, 'ryu.svg'),
    SkinInfo('akuma', 'Akuma', 'Val', 'crossover', 'Street Fighter', 18000, 'akuma.svg'),
    SkinInfo('ken', 'Ken', 'Petra', 'crossover', 'Street Fighter', 18000, 'ken.svg'),
    SkinInfo('m_bison', 'M. Bison', 'Thor', 'crossover', 'Street Fighter', 18000, 'm_bison.svg'),
    SkinInfo('dhalsim', 'Dhalsim', 'Rayman', 'crossover', 'Street Fighter', 17000, 'dhalsim.svg'),
    SkinInfo('luke_sf', 'Luke', 'Cross', 'crossover', 'Street Fighter', 17000, 'luke_sf.svg'),
    SkinInfo('sakura', 'Sakura', 'Lin Fei', 'crossover', 'Street Fighter', 17000, 'sakura.svg'),
    SkinInfo('darth_vader', 'Darth Vader', 'Ezio', 'crossover', 'Star Wars', 20000, 'darth_vader.svg'),
    SkinInfo('anakin_skywalker', 'Anakin Skywalker', 'Ezio', 'crossover', 'Star Wars', 19000, 'anakin_skywalker.svg'),
    SkinInfo('obi_wan_kenobi', 'Obi-Wan Kenobi', 'Val', 'crossover', 'Star Wars', 19000, 'obi_wan_kenobi.svg'),
    SkinInfo('ahsoka_tano', 'Ahsoka Tano', 'Asuri', 'crossover', 'Star Wars', 19000, 'ahsoka_tano.svg'),
    SkinInfo('darth_maul', 'Darth Maul', 'Hattori', 'crossover', 'Star Wars', 19500, 'darth_maul.svg'),
    SkinInfo('the_mandalorian', 'The Mandalorian', 'Ada', 'crossover', 'Star Wars', 19000, 'the_mandalorian.svg'),
    SkinInfo('han_solo', 'Han Solo', 'Cross', 'crossover', 'Star Wars', 18000, 'han_solo.svg'),
    SkinInfo('chewbacca', 'Chewbacca', 'Thatch', 'crossover', 'Star Wars', 18000, 'chewbacca.svg'),
    SkinInfo('luke_skywalker', 'Luke Skywalker', 'Arcadia', 'crossover', 'Star Wars', 19000, 'luke_skywalker.svg'),
    SkinInfo('general_grievous', 'General Grievous', 'Mako', 'crossover', 'Star Wars', 19500, 'general_grievous.svg'),
    SkinInfo('kay_vess', 'Kay Vess', 'Isaiah', 'crossover', 'Star Wars', 17000, 'kay_vess.svg'),
    SkinInfo('eren_yeager', 'Eren Yeager', 'Red Raptor', 'crossover', 'Attack on Titan', 19000, 'eren_yeager.svg'),
    SkinInfo('mikasa_ackerman', 'Mikasa', 'Queen Nai', 'crossover', 'Attack on Titan', 19000, 'mikasa_ackerman.svg'),
    SkinInfo('levi_ackerman', 'Levi', 'Asuri', 'crossover', 'Attack on Titan', 19500, 'levi_ackerman.svg'),
    SkinInfo('aang', 'Aang', 'Wu Shang', 'crossover', 'Avatar', 18500, 'aang.svg'),
    SkinInfo('toph', 'Toph', 'Kor', 'crossover', 'Avatar', 18000, 'toph.svg'),
    SkinInfo('zuko', 'Zuko', 'Hattori', 'crossover', 'Avatar', 18500, 'zuko.svg'),
    SkinInfo('devil_jin', 'Devil Jin', 'Zariel', 'crossover', 'Tekken', 18500, 'devil_jin.svg'),
    SkinInfo('yoshimitsu', 'Yoshimitsu', 'Jiro', 'crossover', 'Tekken', 18000, 'yoshimitsu.svg'),
    SkinInfo('nina_williams', 'Nina Williams', 'Lucien', 'crossover', 'Tekken', 18000, 'nina_williams.svg'),
    SkinInfo('spongebob', 'SpongeBob SquarePants', 'Rayman', 'crossover', 'Bob Esponja', 19000, 'spongebob.svg'),
    SkinInfo('patrick_star', 'Patrick Star', 'Teros', 'crossover', 'Bob Esponja', 18500, 'patrick_star.svg'),
    SkinInfo('sandy_cheeks', 'Sandy Cheeks', 'Cassidy', 'crossover', 'Bob Esponja', 18000, 'sandy_cheeks.svg'),
    SkinInfo('shrek', 'Shrek', 'Xull', 'crossover', 'Shrek', 18500, 'shrek.svg'),
    SkinInfo('fiona', 'Fiona', 'Tezca', 'crossover', 'Shrek', 18000, 'fiona.svg'),
    SkinInfo('puss_in_boots', 'Puss in Boots', 'Asuri', 'crossover', 'Shrek', 18000, 'puss_in_boots.svg'),
    SkinInfo('mega_man', 'Mega Man', 'Vivi', 'crossover', 'Mega Man', 18500, 'mega_man.svg'),
    SkinInfo('alucard', 'Alucard', 'Ezio', 'crossover', 'Castlevania', 18500, 'alucard.svg'),
    SkinInfo('simon_belmont', 'Simon Belmont', 'Jhala', 'crossover', 'Castlevania', 18000, 'simon_belmont.svg'),
    SkinInfo('master_chief', 'The Master Chief', 'Isaiah', 'crossover', 'Halo', 19000, 'master_chief.svg'),
    SkinInfo('arbiter', 'The Arbiter', 'Sidra', 'crossover', 'Halo', 18500, 'arbiter.svg'),
    SkinInfo('tiny_tina', 'Tiny Tina', 'Scarlet', 'crossover', 'Borderlands', 17500, 'tiny_tina.svg'),
    SkinInfo('krieg', 'Krieg', 'Barraza', 'crossover', 'Borderlands', 17500, 'krieg.svg'),
    SkinInfo('lilith', 'Lilith', 'Reno', 'crossover', 'Borderlands', 17500, 'lilith.svg'),
    SkinInfo('po', 'Po', 'Wu Shang', 'crossover', 'Kung Fu Panda', 18000, 'po.svg'),
    SkinInfo('tai_lung', 'Tai Lung', 'Mordex', 'crossover', 'Kung Fu Panda', 19000, 'tai_lung.svg'),
    SkinInfo('tigress', 'Tigress', 'Asuri', 'crossover', 'Kung Fu Panda', 17500, 'tigress.svg'),
    SkinInfo('leonardo', 'Leonardo', 'Jiro', 'crossover', 'Tartarugas Ninja', 17500, 'leonardo.svg'),
    SkinInfo('raphael', 'Raphael', 'Ragnir', 'crossover', 'Tartarugas Ninja', 17500, 'raphael.svg'),
    SkinInfo('donatello', 'Donatello', 'Mirage', 'crossover', 'Tartarugas Ninja', 17500, 'donatello.svg'),
    SkinInfo('michelangelo', 'Michelangelo', 'Val', 'crossover', 'Tartarugas Ninja', 17500, 'michelangelo.svg'),
    SkinInfo('rick', 'Rick', 'Barraza', 'crossover', 'The Walking Dead', 17000, 'rick.svg'),
    SkinInfo('daryl', 'Daryl', 'Ember', 'crossover', 'The Walking Dead', 17000, 'daryl.svg'),
    SkinInfo('michonne', 'Michonne', 'Koji', 'crossover', 'The Walking Dead', 17500, 'michonne.svg'),
    SkinInfo('negan', 'Negan', 'Jaeyun', 'crossover', 'The Walking Dead', 17500, 'negan.svg'),
    SkinInfo('maggie', 'Maggie', 'Jhala', 'crossover', 'The Walking Dead', 16500, 'maggie.svg'),
    SkinInfo('snake_eyes', 'Snake Eyes', 'Thatch', 'crossover', 'G.I. Joe', 17500, 'snake_eyes.svg'),
    SkinInfo('storm_shadow', 'Storm Shadow', 'Koji', 'crossover', 'G.I. Joe', 17500, 'storm_shadow.svg'),
    SkinInfo('john_cena', 'John Cena', 'Hattori', 'crossover', 'WWE', 17500, 'john_cena.svg'),
    SkinInfo('the_rock', 'The Rock', 'Sentinel', 'crossover', 'WWE', 17500, 'the_rock.svg'),
    SkinInfo('the_undertaker', 'The Undertaker', 'Thor', 'crossover', 'WWE', 17500, 'the_undertaker.svg'),
    SkinInfo('becky_lynch', 'Becky Lynch', 'Gnash', 'crossover', 'WWE', 16500, 'becky_lynch.svg'),
    SkinInfo('macho_man', 'Macho Man', 'Ulgrim', 'crossover', 'WWE', 17500, 'macho_man.svg'),
    SkinInfo('asuka_wwe', 'Asuka', 'Queen Nai', 'crossover', 'WWE', 16500, 'asuka_wwe.svg'),
    SkinInfo('roman_reigns', 'Roman Reigns', 'Teros', 'crossover', 'WWE', 17500, 'roman_reigns.svg'),
    SkinInfo('xavier_woods', 'Xavier Woods', 'Bödvar', 'crossover', 'WWE', 17000, 'xavier_woods.svg'),
    SkinInfo('heatblast', 'Heatblast', 'Ada', 'crossover', 'Ben 10', 17500, 'heatblast.svg'),
    SkinInfo('four_arms', 'Four Arms', 'Kor', 'crossover', 'Ben 10', 17500, 'four_arms.svg'),
    SkinInfo('diamondhead', 'Diamondhead', 'Caspian', 'crossover', 'Ben 10', 17500, 'diamondhead.svg'),
    SkinInfo('finn', 'Finn', 'Jhala', 'crossover', 'Hora de Aventura', 17500, 'finn.svg'),
    SkinInfo('jake', 'Jake', 'Kor', 'crossover', 'Hora de Aventura', 18000, 'jake.svg'),
    SkinInfo('princess_bubblegum', 'Princess Bubblegum', 'Lord Vraxx', 'crossover', 'Hora de Aventura', 17000, 'princess_bubblegum.svg'),
    SkinInfo('garnet', 'Garnet', 'Petra', 'crossover', 'Steven Universe', 17500, 'garnet.svg'),
    SkinInfo('stevonnie', 'Stevonnie', 'Val', 'crossover', 'Steven Universe', 17500, 'stevonnie.svg'),
    SkinInfo('amethyst', 'Amethyst', 'Xull', 'crossover', 'Steven Universe', 17000, 'amethyst.svg'),
    SkinInfo('pearl', 'Pearl', 'Kaya', 'crossover', 'Steven Universe', 17000, 'pearl.svg'),
    SkinInfo('shovel_knight', 'Shovel Knight', 'Gnash', 'crossover', 'Shovel Knight', 17000, 'shovel_knight.svg'),
    SkinInfo('black_knight', 'Black Knight', 'Orion', 'crossover', 'Shovel Knight', 17500, 'black_knight.svg'),
    SkinInfo('specter_knight', 'Specter Knight', 'Nix', 'crossover', 'Shovel Knight', 17500, 'specter_knight.svg'),
    SkinInfo('plague_knight', 'Plague Knight', 'Caspian', 'crossover', 'Shovel Knight', 17000, 'plague_knight.svg'),
    SkinInfo('king_knight', 'King Knight', 'Sir Roland', 'crossover', 'Shovel Knight', 17000, 'king_knight.svg'),
    SkinInfo('enchantress', 'Enchantress', 'Fait', 'crossover', 'Shovel Knight', 17000, 'enchantress.svg'),
    SkinInfo('hellboy', 'Hellboy', 'Cross', 'crossover', 'Hellboy', 17500, 'hellboy.svg'),
    SkinInfo('daimio', 'Daimio', 'Mordex', 'crossover', 'Hellboy', 17500, 'daimio.svg'),
    SkinInfo('gruagach', 'Gruagach', 'Teros', 'crossover', 'Hellboy', 17000, 'gruagach.svg'),
    SkinInfo('nimue', 'Nimue', 'Dusk', 'crossover', 'Hellboy', 17000, 'nimue.svg'),
    SkinInfo('lara_croft', 'Lara Croft', 'Diana', 'crossover', 'Tomb Raider', 17500, 'lara_croft.svg'),
    SkinInfo('survivor_lara_croft', 'Survivor Lara Croft', 'Diana', 'crossover', 'Tomb Raider', 17500, 'survivor_lara_croft.svg'),
    SkinInfo('eivor', 'Eivor', 'Brynn', 'crossover', "Assassin's Creed", 17500, 'eivor.svg'),
    SkinInfo('globox', 'Globox', 'Cassidy', 'crossover', 'Rayman', 16500, 'globox.svg'),
    SkinInfo('barbara', 'Barbara', 'Brynn', 'crossover', 'Rayman', 16500, 'barbara.svg'),
    SkinInfo('ranno_wushang', 'Ranno Wu Shang', 'Wu Shang', 'crossover', 'Rivals of Aether', 16500, 'ranno_wushang.svg'),
    SkinInfo('adidas_raptor', 'adidas Raptor', 'Red Raptor', 'crossover', 'adidas', 16000, 'adidas_raptor.svg'),
    # Additional Battle Pass & Flagship Legendary Shop Skins (including newest Legends like Morgwyn!)
    SkinInfo('archfiend_zariel', 'Archfiend Zariel', 'Zariel', 'battle_pass', 'Passe de Batalha 1', 12500, 'archfiend_zariel.svg'),
    SkinInfo('master_blacksmith_ulgrim', 'Master Blacksmith Ulgrim', 'Ulgrim', 'battle_pass', 'Passe de Batalha 3', 12500, 'master_blacksmith_ulgrim.svg'),
    SkinInfo('royal_warrior_thor', 'Royal Warrior Thor', 'Thor', 'battle_pass', 'Passe de Batalha 3', 12500, 'royal_warrior_thor.svg'),
    SkinInfo('leonidas_onyx', 'Leonidas Onyx', 'Onyx', 'battle_pass', 'Passe de Batalha 5', 13000, 'leonidas_onyx.svg'),
    SkinInfo('star_commander_fait', 'Star Commander Fait', 'Fait', 'battle_pass', 'Passe de Batalha 5', 13000, 'star_commander_fait.svg'),
    SkinInfo('astral_core_ada', 'Astral Core Ada', 'Ada', 'battle_pass', 'Passe de Batalha 5', 13000, 'astral_core_ada.svg'),
    SkinInfo('equinox_arcadia', 'Equinox Arcadia', 'Arcadia', 'battle_pass', 'Passe de Batalha 6', 13000, 'equinox_arcadia.svg'),
    SkinInfo('puella_papilio_scarlet', 'Puella Papilio Scarlet', 'Scarlet', 'battle_pass', 'Passe de Batalha 6', 13000, 'puella_papilio_scarlet.svg'),
    SkinInfo('deathcap_dusk', 'Deathcap Dusk', 'Dusk', 'battle_pass', 'Passe de Batalha 6', 13000, 'deathcap_dusk.svg'),
    SkinInfo('master_of_night_asuri', 'Master of Night Asuri', 'Asuri', 'battle_pass', 'Passe de Batalha 11', 13500, 'master_of_night_asuri.svg'),
    SkinInfo('indomitable_daylight_kor', 'Indomitable Daylight Kor', 'Kor', 'battle_pass', 'Passe de Batalha 11', 13500, 'indomitable_daylight_kor.svg'),
    SkinInfo('future_nokizaru_koji', 'Future Nokizaru Koji', 'Koji', 'battle_pass', 'Passe de Batalha 12', 14000, 'future_nokizaru_koji.svg'),
    SkinInfo('modern_monomi_val', 'Modern Monomi Val', 'Val', 'battle_pass', 'Passe de Batalha 12', 14000, 'modern_monomi_val.svg'),
    SkinInfo('sengoku_rappa_petra', 'Sengoku Rappa Petra', 'Petra', 'battle_pass', 'Passe de Batalha 12', 14000, 'sengoku_rappa_petra.svg'),
    SkinInfo('oathsworn_morgwyn', 'Oathsworn Morgwyn', 'Morgwyn', 'mythic', 'Lendária Exclusiva (Loja)', 22000, 'oathsworn_morgwyn.svg'),
    SkinInfo('witch_hunter_morgwyn', 'Witch Hunter Morgwyn', 'Morgwyn', 'mythic', 'Lendária Exclusiva (Loja)', 20000, 'witch_hunter_morgwyn.svg'),
    SkinInfo('holy_justiciar_vera', 'Holy Justiciar Vera', 'Lady Vera', 'mythic', 'Lendária Exclusiva (Loja)', 21000, 'holy_justiciar_vera.svg'),
    SkinInfo('werebeast_rupture', 'Werebeast Rupture', 'Rupture', 'mythic', 'Lendária Exclusiva (Loja)', 21000, 'werebeast_rupture.svg'),
    SkinInfo('god_of_boar_aurus', 'God of Boar Aurus', 'Aurus', 'mythic', 'Lendária Exclusiva (Loja)', 21000, 'god_of_boar_aurus.svg'),
    SkinInfo('golden_gladiator_zuva', 'Golden Gladiator Zuva', 'King Zuva', 'mythic', 'Lendária Exclusiva (Loja)', 20000, 'golden_gladiator_zuva.svg'),
    SkinInfo('desktop_butterfly_ransom', 'Desktop Butterfly Ransom', 'Ransom', 'mythic', 'Lendária Exclusiva (Loja)', 20000, 'desktop_butterfly_ransom.svg'),
    SkinInfo('ronin_seven', 'Ronin Seven', 'Seven', 'mythic', 'Lendária Exclusiva (Loja)', 19000, 'ronin_seven.svg'),
    SkinInfo('digiracer_thea', 'DigiRacer Thea', 'Thea', 'mythic', 'Lendária Exclusiva (Loja)', 19000, 'digiracer_thea.svg'),
    SkinInfo('coatl_loki', 'Coatl Loki', 'Loki', 'mythic', 'Lendária Exclusiva (Loja)', 19500, 'coatl_loki.svg'),
    SkinInfo('hugin_munin', 'Hugin', 'Munin', 'mythic', 'Lendária Exclusiva (Loja)', 19500, 'hugin_munin.svg'),
    SkinInfo('formal_deco_vector', 'Formal Deco Vector', 'Vector', 'mythic', 'Edição Especial (Loja)', 19000, 'formal_deco_vector.svg'),
    SkinInfo('athena_kaya', 'Athena Kaya', 'Kaya', 'mythic', 'Lendária Exclusiva (Loja)', 21000, 'athena_kaya.svg'),
    SkinInfo('poseidon_thatch', 'Poseidon Thatch', 'Thatch', 'mythic', 'Lendária Exclusiva (Loja)', 21000, 'poseidon_thatch.svg'),
]

SKINS_BY_ID: dict[str, SkinInfo] = {s.skin_id: s for s in SKINS_CATALOG}
SKINS_BY_LEGEND: dict[str, list[SkinInfo]] = {}
for _s in SKINS_CATALOG:
    SKINS_BY_LEGEND.setdefault(_s.legend_name.lower(), []).append(_s)


def get_skin_info(skin_id: Optional[str]) -> Optional[SkinInfo]:
    if not skin_id:
        return None
    return SKINS_BY_ID.get(skin_id)


def list_skins_for_legend(legend_name: str) -> list[SkinInfo]:
    canonical = normalize_legend(legend_name)
    return list(SKINS_BY_LEGEND.get(canonical.lower(), []))


def resolve_player_portrait(legend_name: str, equipped_skin_id: Optional[str] = None) -> str:
    """Return the official Crossover/Skin SVG URL when equipped for this legend, else the classic legend PNG."""
    skin = get_skin_info(equipped_skin_id)
    if skin and normalize_legend(legend_name).lower() == skin.legend_name.lower():
        return skin.portrait_url
    return legend_portrait_url(legend_name)


def skin_metadata_for_legend(legend_name: str, equipped_skin_id: Optional[str] = None) -> dict:
    skin = get_skin_info(equipped_skin_id)
    if skin and normalize_legend(legend_name).lower() == skin.legend_name.lower():
        return {
            "equipped_skin_id": skin.skin_id,
            "equipped_skin_name": skin.name,
            "equipped_skin_category": skin.category,
            "equipped_skin_origin": skin.origin,
            "portrait": skin.portrait_url,
        }
    return {
        "equipped_skin_id": None,
        "equipped_skin_name": None,
        "equipped_skin_category": None,
        "equipped_skin_origin": None,
        "portrait": legend_portrait_url(legend_name),
    }
