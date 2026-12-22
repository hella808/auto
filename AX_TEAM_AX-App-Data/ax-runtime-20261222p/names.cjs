// Only exact first names. Ambiguous forms such as Саша, Женя, Валя are omitted.
const names=new Set((
'аврора агата аглая агнесса агния ада аделина адель азалия аида айгуль айгерим аксинья алевтина александра алёна алена алина алиса алия алла альбина амина анастасия ангелина анжелика анжела анна антонина анфиса аня анюта анечка арина асель ася аэлита '+
'белла богдана валентина валерия варвара варя василиса василина вера вероника виолетта виктория вика виталина влада владислава галина галя гульнара гузель '+
'дана дарина дарья дария даша дашенька диана дина динара ева евгения евдокия екатерина елена елизавета есения жанна жасмин залина зинаида злата зоя '+
'инна ирина ира ирочка ириша иришка инга изабелла ия илона карина катерина катя катюша камилла камила кира кристина ксения ксюша ксюня '+
'лада лариса лера лена леночка леся лилия лиля лиза лина лиана лидия лида любовь люба людмила люда люся майя маргарита рита марина мария марья марьяна маруся маша машенька милана милена мила мирослава '+
'надежда надя настя настюша наталия наталья наташа наташенька нелли ника нина нонна оксана олеся оля оленька ольга поля полина раиса регина римма роза руслана '+
'сабина светлана света светочка светик серафима снежана софия софья соня стелла таисия тамара таня танюша татьяна ульяна элина элла эльвира эмилия юлия юля юлиана юлечка яна янина ярослава '+
'alena alyona alina alisa alexandra aleksandra alla anastasia anastasiya angelina anna anya arina daria darya dasha diana ekaterina katerina elena elizaveta eva evgeniya galina inna irina katya kristina kseniya ksenia ksyusha larisa lena lilia lina lisa lyudmila maria mariya marina margarita masha milana nadezhda nastya natalia nataliya natalya natasha nina oksana olga olesya polina sofia svetlana tatiana tatyana valentina valeria valeriya veronika victoria viktoria viktoriya yana yulia yuliya julia'
).replaceAll('ё','е').split(/\s+/));
function femaleName(label){
  const first=String(label||'').normalize('NFKC').toLowerCase().replaceAll('ё','е')
    .replace(/^[^\p{L}\d]+/u,'').split(/[\s\-–—]+/)[0].replace(/[^\p{L}\d]+$/u,'');
  return names.has(first);
}
module.exports={femaleName};
