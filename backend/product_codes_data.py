"""
Códigos internos oficiales de Shiny Skin (fuente: SHINY SKIN 2026.xlsx).
Mapea los 178 SKUs del catálogo oficial (307 códigos individuales SS### y LM###,
incluyendo el desglose exacto por tono/aroma en los 39 productos con variantes).
"""

CATALOG_CODES_SYNC_VERSION = '2026-excel-codes-v1'

PRODUCT_EXCEL_CODES = {
    # ==================== SKINCARE ====================
    # The Ordinary
    'SKN-ORD-001': {'codigo': 'SS003'},   # Glycolic Acid 7% Toning Solution (240 ml)
    'SKN-ORD-002': {'codigo': 'SS025'},   # Glycolic Acid 7% Toning Solution (100 ml)
    'SKN-ORD-003': {'codigo': 'SS001'},   # Niacinamide 10% + Zinc 1% (30 ml)
    'SKN-ORD-004': {'codigo': 'SS138'},   # Niacinamide 10% + Zinc 1% (60 ml)
    'SKN-ORD-005': {'codigo': 'SS002'},   # Hyaluronic Acid 2% + B5
    'SKN-ORD-006': {'codigo': 'SS005'},   # AHA 30% + BHA 2% Peeling Solution
    'SKN-ORD-007': {'codigo': 'SS028'},   # Caffeine Solution 5% + EGCG
    'SKN-ORD-008': {'codigo': 'SS004'},   # Salicylic Acid 2% Solution
    'SKN-ORD-009': {'codigo': 'SS006'},   # Retinol 0.5% in Squalane
    'SKN-ORD-010': {'codigo': 'SS144'},   # Retinol 1% in Squalane
    'SKN-ORD-011': {'codigo': 'SS031'},   # Lactic Acid 10% + HA
    'SKN-ORD-012': {'codigo': 'SS136'},   # Azelaic Acid Suspension 10%
    'SKN-ORD-013': {'codigo': 'SS030'},   # Vitamin C Suspension 23% + HA Spheres 2%
    'SKN-ORD-014': {'codigo': 'SS007'},   # Multi-Peptide Lash and Brow Serum
    'SKN-ORD-015': {'codigo': 'SS060'},   # The Acne Set (3 Productos)

    # CeraVe
    'SKN-CRV-001': {'codigo': 'SS113'},   # Foaming Facial Cleanser (19 oz)
    'SKN-CRV-002': {'codigo': 'SS020'},   # Foaming Facial Cleanser (16 oz)
    'SKN-CRV-003': {'codigo': 'SS009'},   # Foaming Facial Cleanser (12 oz)
    'SKN-CRV-004': {'codigo': 'SS114'},   # Foaming Facial Cleanser (8 oz)
    'SKN-CRV-005': {'codigo': 'SS021'},   # Foaming Facial Cleanser (3 oz)
    'SKN-CRV-006': {'codigo': 'SS047'},   # Acne Control Cleanser (16 oz)
    'SKN-CRV-007': {'codigo': 'SS008'},   # Acne Control Cleanser (12 oz)
    'SKN-CRV-008': {'codigo': 'SS115'},   # Acne Control Cleanser (8 oz)
    'SKN-CRV-009': {'codigo': 'SS023'},   # Acne Foaming Cream Cleanser
    'SKN-CRV-010': {'codigo': 'SS012'},   # Resurfacing Retinol Serum
    'SKN-CRV-011': {'codigo': 'SS011'},   # Acne Control Gel
    'SKN-CRV-012': {'codigo': 'SS013'},   # Eye Repair Cream
    'SKN-CRV-013': {'codigo': 'SS022'},   # Daily Moisturizing Lotion (12 oz)
    'SKN-CRV-014': {'codigo': 'SS143'},   # Moisturizing Cream (19 oz)
    'SKN-CRV-015': {'codigo': 'SS130'},   # AM Facial Moisturizing Lotion SPF 30
    'SKN-CRV-016': {'codigo': 'SS131'},   # PM Facial Moisturizing Lotion
    'SKN-CRV-017': {'codigo': 'SS048'},   # Renewing SA Cleanser (16 oz)
    'SKN-CRV-018': {'codigo': 'SS010'},   # Renewing SA Cleanser (8 oz)
    'SKN-CRV-019': {'codigo': 'SS142'},   # Hydrating Facial Cleanser (16 oz)
    'SKN-CRV-020': {'codigo': 'SS033'},   # Hydrating Facial Cleanser (12 oz)

    # Neutrogena
    'SKN-NTG-001': {'codigo': 'SS122'},   # Hydro Boost City Shield SPF 25
    'SKN-NTG-002': {'codigo': 'SS133'},   # Ultra Sheer Dry-Touch Sunscreen SPF 70

    # Cetaphil
    'SKN-CTP-001': {'codigo': 'SS068'},   # Daily Facial Cleanser (20 oz)
    'SKN-CTP-002': {'codigo': 'SS032'},   # Daily Facial Cleanser (16 oz)

    # Eucerin
    'SKN-EUC-001': {'codigo': 'SS016'},   # Sun Oil Control FPS 50+ Sin Color
    'SKN-EUC-002': {
        'codigos_tonos': {
            'Claro': 'SS058',
            'Medio': 'SS059',
        },
    },
    'SKN-EUC-003': {'codigo': 'SS066'},   # Photoaging Control Fluid FPS 50+
    'SKN-EUC-004': {'codigo': 'SS067'},   # Pigment Control Fluid FPS 50+

    # La Roche-Posay
    'SKN-LRP-001': {'codigo': 'SS108'},   # Effaclar Purifying Foaming Gel Cleanser
    'SKN-LRP-002': {'codigo': 'SS085'},   # Toleriane Purifying Foaming Facial Cleanser

    # Bioderma
    'SKN-BDM-001': {'codigo': 'SS050'},   # Sensibio Gel Moussant (500 ml)
    'SKN-BDM-002': {'codigo': 'SS019'},   # Sensibio Gel Moussant (200 ml)
    'SKN-BDM-003': {'codigo': 'SS049'},   # Sébium Gel Moussant (500 ml)
    'SKN-BDM-004': {'codigo': 'SS018'},   # Sébium Gel Moussant (200 ml)
    'SKN-BDM-005': {
        'codigos_tonos': {
            'Sébium (Piel Mixta/Grasa)': 'SS137',
            'Sensibio (Piel Sensible)': 'SS132',
        },
    },

    # Good Molecules
    'SKN-GDM-001': {'codigo': 'SS044'},   # Niacinamide Serum
    'SKN-GDM-002': {'codigo': 'SS043'},   # Hyaluronic Acid Serum
    'SKN-GDM-003': {'codigo': 'SS096'},   # Gentle Retinol Cream
    'SKN-GDM-004': {'codigo': 'SS042'},   # Discoloration Correcting Serum
    'SKN-GDM-005': {'codigo': 'SS087'},   # Discoloration Correcting Body Treatment
    'SKN-GDM-006': {'codigo': 'SS046'},   # Pimple Patches (60 uds)
    'SKN-GDM-007': {'codigo': 'SS086'},   # Hydrating Facial Cleansing Gel
    'SKN-GDM-008': {'codigo': 'SS088'},   # Niacinamide Brightening Toner
    'SKN-GDM-009': {'codigo': 'SS045'},   # Yerba Mate Wake Up Eye Gel

    # TOCOBO (Skincare)
    'SKN-TCB-001': {'codigo': 'SS027'},   # Cotton Soft Sun Stick
    'SKN-TCB-002': {'codigo': 'SS038'},   # Bio Watery Sun Cream
    'SKN-TCB-003': {'codigo': 'SS052'},   # Cica Cooling Sun Stick
    'SKN-TCB-004': {'codigo': 'SS121'},   # Cica Calming Sun Serum

    # Beauty of Joseon
    'SKN-BOJ-001': {'codigo': 'SS029'},   # Matte Sun Stick Mugwort + Camelia
    'SKN-BOJ-002': {'codigo': 'SS065'},   # Relief Sun Aqua-Fresh
    'SKN-BOJ-003': {'codigo': 'SS127'},   # Relief Sun Rice + Probiotics

    # COSRX
    'SKN-CSX-001': {'codigo': 'SS026'},   # Acne Pimple Master Patch
    'SKN-CSX-002': {'codigo': 'SS035'},   # Low pH Good Morning Gel Cleanser (150 ml)
    'SKN-CSX-003': {'codigo': 'SS080'},   # Low pH Good Morning Gel Cleanser (50 ml)
    'SKN-CSX-004': {'codigo': 'SS037'},   # Centella Water Alcohol-Free Toner
    'SKN-CSX-005': {'codigo': 'SS036'},   # Aloe Soothing Sun Cream
    'SKN-CSX-006': {'codigo': 'SS053'},   # Advanced Snail 92 All in One Cream
    'SKN-CSX-007': {'codigo': 'SS107'},   # Centella Blemish Cream

    # SKIN1004
    'SKN-S14-001': {'codigo': 'SS054'},   # Madagascar Centella Light Cleansing Oil
    'SKN-S14-002': {'codigo': 'SS097'},   # Madagascar Centella Ampoule Foam
    'SKN-S14-003': {'codigo': 'SS071'},   # Madagascar Centella Double Cleansing Duo
    'SKN-S14-004': {'codigo': 'SS083'},   # Madagascar Centella Ampoule (100 ml)
    'SKN-S14-005': {'codigo': 'SS057'},   # Madagascar Centella Ampoule (55 ml)
    'SKN-S14-006': {'codigo': 'SS098'},   # Madagascar Centella Travel Kit
    'SKN-S14-007': {'codigo': 'SS084'},   # Madagascar Centella Ampoule Kit
    'SKN-S14-008': {'codigo': 'SS147'},   # Air-Fit Suncream Light SPF30
    'SKN-S14-009': {'codigo': 'SS148'},   # Tone Brightening Tone-Up Sunscreen
    'SKN-S14-010': {'codigo': 'SS063'},   # Tone Brightening Capsule Ampoule (100 ml)
    'SKN-S14-011': {'codigo': 'SS064'},   # Tone Brightening Capsule Ampoule (50 ml)
    'SKN-S14-012': {'codigo': 'SS110'},   # Hyalu-Cica Water-Fit Sun Serum Twin Pack
    'SKN-S14-013': {'codigo': 'SS135'},   # Hyalu-Cica Water-Fit Sun Serum (100 ml)
    'SKN-S14-014': {'codigo': 'SS104'},   # Hyalu-Cica Water-Fit Sun Serum (50 ml)
    'SKN-S14-015': {'codigo': 'SS134'},   # Hyalu-Cica Travel Kit
    'SKN-S14-016': {'codigo': 'SS145'},   # Poremizing Travel Kit
    'SKN-S14-017': {'codigo': 'SS090'},   # Poremizing Fresh Ampoule (100 ml)
    'SKN-S14-018': {'codigo': 'SS126'},   # Poremizing Light Gel Cream
    'SKN-S14-019': {'codigo': 'SS081'},   # Poremizing Quick Clay Stick Mask
    'SKN-S14-020': {'codigo': 'SS146'},   # Poremizing Velvet Finish Sunscreen
    'SKN-S14-021': {'codigo': 'SS109'},   # Tea-Trica Relief Ampoule
    'SKN-S14-022': {'codigo': 'SS123'},   # Probio-Cica Bakuchiol Eye Cream

    # K-SECRET, Elizavecca, celimax, Anua, Purito, #OOTD, Dr. Althea, medicube, Biodance, JUMISO, Vichy, mixsoon
    'SKN-KSC-001': {'codigo': 'SS125'},   # SEOUL 1988 Eye Cream Retinal Liposome 4%
    'SKN-ELZ-001': {'codigo': 'SS070'},   # Witch Piggy Hell Pore Blemish Spot Patch
    'SKN-CLX-001': {'codigo': 'SS099'},   # celimax The Real Noni Acne Bubble Cleanser
    'SKN-CLX-002': {'codigo': 'SS116'},   # celimax The Real Noni Energy Ampoule
    'SKN-ANU-001': {'codigo': 'SS100'},   # Anua Niacinamide 10% + TXA 4% Serum
    'SKN-ANU-002': {'codigo': 'SS128'},   # Anua Azelaic Acid 10 Serum
    'SKN-PRT-001': {'codigo': 'SS111'},   # Purito Seoul Mighty Bamboo Panthenol Cream
    'SKN-OTD-001': {'codigo': 'SS105'},   # #OOTD Star Spot Patch
    'SKN-DRA-001': {'codigo': 'SS106'},   # Dr. Althea 345 Relief Cream
    'SKN-DRA-002': {'codigo': 'SS112'},   # Dr. Althea 345 Relief Cream Mist
    'SKN-MDC-001': {'codigo': 'SS117'},   # medicube Collagen Jelly Cream
    'SKN-MDC-002': {'codigo': 'SS119'},   # medicube PDRN Pink Collagen Capsule Cream
    'SKN-MDC-003': {'codigo': 'SS120'},   # medicube TXA Niacinamide Capsule Cream
    'SKN-MDC-004': {'codigo': 'SS118'},   # medicube Deep Vita C Capsule Cream
    'SKN-MDC-005': {'codigo': 'SS149'},   # medicube PDRN Pink Collagen Volume Multi Balm Stick
    'SKN-MDC-006': {'codigo': 'SS150'},   # medicube PDRN Pink Collagen Gel Mask (Unidad)
    'SKN-BDC-001': {'codigo': 'SS102'},   # Biodance Bio-Collagen Real Deep Mask (Unidad)
    'SKN-BDC-002': {'codigo': 'SS101'},   # Biodance Bio-Collagen Real Deep Mask (SET x 4 uds)
    'SKN-JMS-001': {'codigo': 'SS124'},   # JUMISO Niacinamide 20% Serum
    'SKN-VCH-001': {'codigo': 'SS151'},   # Vichy Minéral 89 Hyaluronic Acid Booster
    'SKN-MXS-001': {'codigo': 'SS153'},   # mixsoon Bean Essence

    # ==================== MAKEUP ====================
    # NYX Professional Makeup
    'MKP-NYX-001': {
        'codigos_tonos': {
            '02 Missed Call': 'LM011',
            '03 Supermodel': 'LM056',
            '04 That\u2019s Chic': 'LM010',
            '05 Newsfeed': 'LM012',
            '07 Scrollin': 'LM013',
            '08 Status Update': 'LM004',
        },
    },
    'MKP-NYX-002': {
        'codigos_tonos': {
            'U Know Butta': 'LM113',
            'Had Butta': 'LM115',
            'Getting Butta': 'LM114',
            'Feeling Butta': 'LM112',
        },
    },
    'MKP-NYX-003': {'codigo': 'LM158'},   # Buttermelt Bronzer – All Butta'd Up
    'MKP-NYX-004': {'codigo': 'LM137'},   # Epic Ink Waterproof Liquid Eyeliner
    'MKP-NYX-005': {'codigo': 'LM139'},   # The Brow Glue Instant Brow Styler
    'MKP-NYX-006': {
        'codigos_tonos': {
            'Jellybean': 'LM163',
            'Cherry Jelly': 'LM164',
            'Jelly Filled': 'LM162',
        },
    },

    # Rare Beauty
    'MKP-RRE-001': {
        'codigos_tonos': {
            'Joy': 'LM014',
            'Hope': 'LM027',
            'Grateful': 'LM095',
            'Happy': 'LM006',
        },
    },

    # e.l.f.
    'MKP-ELF-001': {
        'codigos_tonos': {
            'Fair Rose': 'LM047',
            'Fair Warm': 'LM025',
            'Fair Beige': 'LM136',
            'Light Ivory': 'LM054',
            'Light Sand': 'LM007',
            'Light Peach': 'LM036',
            'Light Beige': 'LM016',
            'Medium Sand': 'LM001',
            'Medium Beige': 'LM008',
            'Medium Warm': 'LM035',
            'Medium Golden': 'LM053',
            'Medium Neutral': 'LM017',
            'Tan Neutral': 'LM009',
        },
    },
    'MKP-ELF-002': {
        'codigos_tonos': {
            'Peach Perfect': 'LM052',
            'Dusty Rosé': 'LM019',
            'Suave Mauve': 'LM020',
            'Coral Crush': 'LM018',
            'Comin\u2019 in hot Pink': 'LM022',
            'Berry Well': 'LM021',
            'Pinky Promise': 'LM034',
        },
    },
    'MKP-ELF-003': {
        'codigos_tonos': {
            '0 Fair': 'LM067',
            '0.5 Fair': 'LM068',
            '1 Fair': 'LM069',
            '2 Fair / Light': 'LM059',
            '4 Medium Neutral': 'LM057',
            '5 Medium': 'LM058',
        },
    },
    'MKP-ELF-004': {
        'codigos_tonos': {
            'Dark Cocoa': 'LM065',
            'Truth or Bare': 'LM063',
            'Spill the tea': 'LM064',
            'Baddest Beige': 'LM117',
            'Mauve Aside': 'LM118',
        },
    },
    'MKP-ELF-005': {
        'codigos_tonos': {
            'Pink Quartz': 'LM050',
            'Red Delicious': 'LM048',
            'Honey Talks': 'LM116',
            'Rose Envy': 'LM049',
            'Jam Session': 'LM055',
        },
    },
    'MKP-ELF-006': {
        'codigos_tonos': {
            'Vanilla Toffee': 'LM108',
            'Yummy Gummy': 'LM109',
            'Strawberry Shortcake': 'LM111',
            'Wild Cherry': 'LM110',
        },
    },
    'MKP-ELF-007': {'codigo': 'LM002'},   # Power Grip Primer
    'MKP-ELF-008': {'codigo': 'LM003'},   # Power Grip Primer + 4% Niacinamide
    'MKP-ELF-009': {
        'codigos_tonos': {
            'Mango & Watermelon': 'LM159',
            'Bubblegum & Cherry': 'LM160',
        },
    },
    'MKP-ELF-010': {
        'codigos_tonos': {
            'Soft Pearl Era': 'LM140',
            'Prosecco Poppin': 'LM143',
        },
    },
    'MKP-ELF-011': {
        'codigos_tonos': {
            'Cherry On Top': 'LM157',
            'Jam Packed': 'LM151',
            'Trufflemaker': 'LM155',
            'Mauve Mentality': 'LM156',
        },
    },
    'MKP-ELF-012': {
        'codigos_tonos': {
            'Cherry Cola': 'LM133',
            'Left On Read': 'LM134',
        },
    },
    'MKP-ELF-013': {
        'codigos_tonos': {
            '1 Fair': 'LM142',
            '2 Fair Light': 'LM141',
        },
    },
    'MKP-ELF-014': {'codigo': 'LM129'},   # Instant Lift Brow Pencil
    'MKP-ELF-015': {
        'codigos_tonos': {
            'Muted Mauve': 'LM170',
            'Plum Intended': 'LM171',
            'Heat Check': 'LM172',
        },
    },

    # SHEGLAM
    'MKP-SHG-001': {
        'codigos_tonos': {
            'Translucent': 'LM005',
            'Taro': 'LM023',
            'Bubblegum': 'LM015',
        },
    },
    'MKP-SHG-002': {
        'codigos_tonos': {
            'On Point': 'LM093',
            'Love Cake': 'LM091',
            'Risky Business': 'LM092',
            'Candy Apple': 'LM094',
            'Fine Carmine': 'LM090',
            'Devoted': 'LM138',
        },
    },

    # MISSHA, ETUDE, TIRTIR
    'MKP-MSH-001': {
        'codigos_tonos': {
            '#13 Bright Beige': 'LM030',
            '#21 Light Beige': 'LM031',
            '#23 Natural Beige': 'LM028',
            '#25 Warm Beige': 'LM032',
            '#27 Honey Beige': 'LM029',
            '#29 Caramel Beige': 'LM026',
        },
    },
    'MKP-ETD-001': {
        'codigos_tonos': {
            'Orange Ade': 'LM051',
            'Cherry Ade': 'LM024',
            'Red Grapefruit Ade': 'LM078',
        },
    },
    'MKP-TIR-001': {
        'codigos_tonos': {
            '17C Porcelain': 'LM037',
            '21N Ivory': 'LM038',
            '23N Sand': 'LM039',
            '25N Mocha': 'LM040',
            '29N Natural Beige': 'LM041',
        },
    },
    'MKP-TIR-002': {
        'codigos_tonos': {
            '17C Porcelain': 'LM042',
            '21N Ivory': 'LM043',
            '23N Sand': 'LM044',
            '25N Mocha': 'LM045',
            '29N Natural Beige': 'LM046',
        },
    },
    'MKP-TIR-003': {'codigo': 'LM062'},   # Mask Fit Makeup Fixer

    # got2b, L'ORÉAL, Aquaphor, Vaseline, BS-MALL, ONE/SIZE
    'MKP-G2B-001': {'codigo': 'LM131'},   # Glued 4 Brows & Edges 2in1 Gel
    'MKP-G2B-002': {'codigo': 'LM161'},   # Glued Styling Spiking Glue
    'MKP-LOR-001': {'codigo': 'LM154'},   # Infallible 3-Second Setting Spray
    'MKP-LOR-002': {'codigo': 'LM130'},   # Telescopic Mascara Waterproof
    'MKP-AQP-001': {'codigo': 'SS056'},   # Aquaphor Lip Repair Stick
    'MKP-VSL-001': {
        'codigos_tonos': {
            'Original': 'SS076',
            'Rosy Lips': 'SS077',
            'Aloe Vera': 'SS078',
            'Cocoa Butter': 'SS079',
        },
    },
    'MKP-BSM-001': {'codigo': 'LM135'},   # BS-MALL Makeup Brush Set 18 Pcs Professional
    'MKP-OSZ-001': {'codigo': 'LM144'},   # ONE/SIZE Mini On 'Til Dawn Setting Spray

    # Maybelline New York
    'MKP-MAY-001': {
        'codigos_tonos': {
            'Petalcore': 'LM126',
            'Mascara Tear': 'LM127',
        },
    },
    'MKP-MAY-002': {'codigo': 'LM061'},   # Sunkisser Liquid Blush – Shades On
    'MKP-MAY-003': {'codigo': 'LM060'},   # Sunkisser Liquid Blush – City Sizzle
    'MKP-MAY-004': {'codigo': 'LM120'},   # Lash Sensational Sky High (Waterproof)
    'MKP-MAY-005': {'codigo': 'LM066'},   # Lash Sensational Sky High (Washable)
    'MKP-MAY-006': {
        'codigos_tonos': {
            'Savant': 'LM152',
            'Exhilarator': 'LM150',
            'Charmer': 'LM153',
        },
    },
    'MKP-MAY-007': {
        'codigos_tonos': {
            'Pearl': 'LM105',
            'Moon': 'LM103',
            'Stone': 'LM104',
            'Petal': 'LM106',
            'Heat': 'LM102',
            'Sweetheart': 'LM107',
        },
    },
    'MKP-MAY-008': {
        'codigos_tonos': {
            'Lippy': 'LM101',
            'Peachy': 'LM097',
            'Coy': 'LM098',
            'Red-Hot': 'LM099',
            'Witty': 'LM096',
            'Royal': 'LM100',
            'Fearless': 'LM128',
        },
    },
    'MKP-MAY-009': {
        'codigos_tonos': {
            '05 Fair': 'LM070',
            '10 Fair Light': 'LM071',
            '15 Light': 'LM072',
            '20 Light Medium': 'LM073',
        },
    },
    'MKP-MAY-010': {
        'codigos_tonos': {
            '124': 'LM124',
            '222': 'LM121',
            '228': 'LM123',
            '235': 'LM125',
            '310': 'LM122',
        },
    },
    'MKP-MAY-011': {
        'codigos_tonos': {
            '110': 'LM148',
            '120': 'LM147',
            '128': 'LM145',
            '220': 'LM146',
            '250': 'LM149',
        },
    },

    # Pixi, TOCOBO (Makeup), rhode, PATRICK TA, HUDA BEAUTY
    'MKP-PIX-001': {
        'codigos_tonos': {
            'Fleur': 'LM077',
            'CheekTone': 'LM074',
            'Juicy': 'LM075',
            'Ruby': 'LM076',
        },
    },
    'MKP-TCB-001': {
        'codigos_tonos': {
            '00 Frozen Berry': 'LM079',
            '04 Bitter Brown': 'LM080',
            '05 Rosy Girl': 'LM082',
            '06 Berry Candy': 'LM081',
            '13 Choco Berry': 'LM083',
            '18 Cozy Pink': 'LM084',
        },
    },
    'MKP-RHD-001': {
        'codigos_tonos': {
            'Ribbon': 'LM085',
            'Toast': 'LM086',
            'Raspberry Jelly': 'LM089',
            'Espresso': 'LM087',
            'PBJ': 'LM088',
        },
    },
    'MKP-PTK-001': {
        'codigos_tonos': {
            'She Goes To The Gym': 'LM166',
            "She's That Girl": 'LM165',
            "She's Blushing": 'LM167',
        },
    },
    'MKP-HDA-001': {
        'codigos_tonos': {
            'Cherry Blossom': 'LM168',
            'Pound Cake': 'LM169',
        },
    },

    # ==================== SELFCARE ====================
    'SLF-MIE-001': {'codigo': 'SS051'},   # MIELLE Rosemary Mint Scalp & Hair Oil
    'SLF-ELZ-001': {'codigo': 'SS055'},   # Elizavecca CER-100 Hair Protein Treatment (100 ml)
    'SLF-ELZ-002': {'codigo': 'SS089'},   # Elizavecca CER-100 Protein Ion Injection (50 ml)
    'SLF-SDJ-001': {'codigo': 'SS072'},   # Sol de Janeiro Cheirosa 40 Perfume Mist
    'SLF-SDJ-002': {'codigo': 'SS074'},   # Sol de Janeiro Cheirosa 59 Perfume Mist
    'SLF-SDJ-003': {'codigo': 'SS075'},   # Sol de Janeiro Cheirosa 62 Perfume Mist
    'SLF-SDJ-004': {'codigo': 'SS073'},   # Sol de Janeiro Cheirosa 68 Perfume Mist
    'SLF-TRH-001': {
        'codigos_tonos': {
            'Coco Colada': 'SS091',
            'Vanilla': 'SS094',
            'Strawberry': 'SS093',
            'Watermelon': 'SS092',
            'Pineapple': 'SS082',
        },
    },
    'SLF-EOS-001': {
        'codigos_tonos': {
            'Vanilla Cashmere': 'SS140',
            'Coconut Waters': 'SS141',
            'Fresh & Cozy': 'SS139',
        },
    },
}
